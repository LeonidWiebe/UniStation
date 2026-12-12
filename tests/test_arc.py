import unittest
from test_line import Backend, Vector
from unistation.arc import ArcSession


def compass_frame(origin, normal, u, v):
    return {
        "origin": tuple(float(value) for value in origin),
        "planeU": tuple(float(value) for value in u),
        "planeV": tuple(float(value) for value in v),
        "planeN": tuple(float(value) for value in normal),
    }


def copy_frame(frame):
    return {key: tuple(frame[key]) for key in ("origin", "planeU", "planeV", "planeN")}


# Same frames as the circle doubles: ordinary XY, and Y-normal through (0, 4, 25).
ORDINARY_PLANE = compass_frame((0, 0, 0), (0, 0, 1), (1, 0, 0), (0, 1, 0))
SHIFTED_PLANE = compass_frame((0, 4, 25), (0, 1, 0), (1, 0, 0), (0, 0, -1))
CURRENT_PLANE = "Choose a point in the current compass plane."


def plane_vectors(frame):
    return (frame["planeU"], frame["planeV"], frame["planeN"])


class ArcBackend(Backend):
    def clear_preview(self):
        self.preview_points = None

    def preview_arc(self, *points):
        self.preview_points = points

    def create_arc(self, *points):
        if self.fail:
            raise RuntimeError("injected failure")
        self.created.append(points)

    def set_circle_plane(self, u, v, normal):
        self.circle_plane = (tuple(u), tuple(v), tuple(normal))


class ArcApi:
    def __init__(self, on_point, on_end):
        self.on_point = on_point
        self.on_end = on_end
        self.frame = copy_frame(ORDINARY_PLANE)

    def getPoint(self, **kwargs):
        self.on_point(**kwargs)

    def endSession(self):
        self.on_end()

    def getCompassInfo(self):
        return copy_frame(self.frame)


class ArcTests(unittest.TestCase):
    def setUp(self):
        self.backend = ArcBackend()
        self.ends = 0
        self.api = ArcApi(self.capture, self.end)
        self.session = ArcSession(self.backend, self.api)
        self.session.start()

    def capture(self, **kwargs):
        self.callbacks = kwargs

    def end(self):
        self.ends += 1

    def seed(self):
        self.session.point(Vector(0), True)
        self.session.point(Vector(5, 5), True)

    def test_three_points_copied_once(self):
        first = Vector(0)
        self.session.point(first, True)
        first.x = 99
        self.session.point(Vector(5, 5), True)
        self.assertEqual(self.backend.created, [])
        self.session.point(Vector(10), True)
        self.session.point(Vector(20), True)
        self.assertEqual(len(self.backend.created), 1)
        self.assertEqual(self.backend.created[0][0].x, 0)
        self.assertEqual(self.backend.circle_plane, plane_vectors(ORDINARY_PLANE))
        self.assertEqual(self.ends, 1)

    def test_duplicates_and_collinear_retry(self):
        self.seed()
        for p in (Vector(0), Vector(5, 5), Vector(10, 10), Vector(10, 10+1e-9)):
            self.session.point(p, True)
        self.assertEqual(len(self.session.points), 2)
        self.assertFalse(self.session.closed)
        self.session.point(Vector(10), True)
        self.assertEqual(len(self.backend.created), 1)

    def test_invalid_plane_and_nonfinite(self):
        for p in (Vector(float('nan')), Vector(float('inf')), Vector(0, 0, 5)):
            self.session.point(p, True)
        self.assertEqual(self.session.points, [])

    def test_cancel_two_points_no_geometry(self):
        self.seed()
        self.callbacks['finishcallback']()
        self.session.cancel()
        self.assertEqual(self.backend.created, [])
        self.assertEqual(self.ends, 1)

    def test_false_callback_cancels(self):
        self.seed()
        self.callbacks['callback'](None, False)
        self.assertTrue(self.session.closed)
        self.assertEqual(self.backend.created, [])

    def test_preview_cleared_when_collinear(self):
        self.seed()
        self.session.move(Vector(10))
        self.assertEqual(len(self.backend.preview_points), 3)
        self.session.move(Vector(10, 10))
        self.assertIsNone(self.backend.preview_points)

    def test_document_switch(self):
        self.seed()
        self.backend.live = False
        self.session.point(Vector(10), True)
        self.assertTrue(self.session.closed)
        self.assertEqual(self.backend.created, [])

    def test_factory_failure(self):
        self.seed()
        self.backend.fail = True
        self.session.point(Vector(10), True)
        self.assertTrue(self.backend.errors)
        self.assertEqual(self.backend.closed, 1)

    def test_tilted_translated_plane(self):
        self.api.frame = copy_frame(SHIFTED_PLANE)
        session = ArcSession(self.backend, self.api, origin=Vector(0, 4, 25))
        session.start()
        session.point(Vector(3), True)
        self.assertEqual(session.points, [])
        self.assertEqual(self.backend.errors[-1], CURRENT_PLANE)
        session.point(Vector(0, 4, 25), True)
        session.point(Vector(0, 4, 30), True)
        session.point(Vector(3, 4, 29), True)
        created = [(point.x, point.y, point.z) for point in self.backend.created[0]]
        self.assertEqual(created, [(0, 4, 25), (0, 4, 30), (3, 4, 29)])
        self.assertEqual(self.backend.circle_plane, plane_vectors(SHIFTED_PLANE))

    def test_compass_change_keeps_accepted_points(self):
        self.session.point(Vector(0), True)
        self.session.point(Vector(5), True)
        self.assertEqual([(point.x, point.y, point.z) for point in self.session.points],
                         [(0, 0, 0), (5, 0, 0)])
        self.api.frame = copy_frame(SHIFTED_PLANE)
        self.session.point(Vector(5, 5), True)
        self.assertEqual(self.backend.errors[-1], CURRENT_PLANE)
        self.assertEqual([(point.x, point.y, point.z) for point in self.session.points],
                         [(0, 0, 0), (5, 0, 0)])
        self.assertEqual(self.backend.created, [])
        self.assertFalse(self.session.closed)
        self.session.move(Vector(5, 5))
        self.assertIsNone(self.backend.preview_points)
        self.session.move(Vector(3, 4, 29))
        self.assertEqual(len(self.backend.preview_points), 3)
        self.session.point(Vector(3, 4, 29), True)
        created = [(point.x, point.y, point.z) for point in self.backend.created[0]]
        self.assertEqual(created, [(0, 0, 0), (5, 0, 0), (3, 4, 29)])
        self.assertEqual(self.backend.circle_plane, plane_vectors(SHIFTED_PLANE))
        self.assertEqual(self.ends, 1)
