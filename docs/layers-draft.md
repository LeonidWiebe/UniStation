# Draft Layer and return appearance — alpha.13

Layer membership is stored in native `Draft Layer.Group`. UniStation preserves
each element's own color, line style and weight separately from Draft's current
appearance. Draft edits to layer membership remain in effect on return.

Откройте **UniStation → Настройки… → Слои → Возврат из Draft**.

- **Восстанавливать оформление автоматически** / **Restore appearance automatically**
  is the default. On workbench entry or document activation, own appearance is
  restored; ByLayer values come from the element's current Draft layer.
- **Спрашивать при различии оформления** / **Ask when appearance differs** opens
  the **Оформление UniStation** / **UniStation appearance** dialog if needed.
  **Восстановить UniStation** / **Restore UniStation** restores saved appearance.
  **Оставить оформление Draft** / **Keep Draft appearance**, or closing the
  dialog, leaves the current appearance for this entry. The reserve remains
  available on the next entry. Membership is not rolled back.

Apply/OK save the preference in the current FreeCAD profile. Cancel preserves
the previous preference. Saving the preference alone does not change the open
document. Pure Draft documents without UniStation appearance metadata are left
unchanged. If appearance changed while the question was open, the newer view is
preserved for that entry.

Use a copy of an FCStd file when checking a new build. Earlier accepted source
checks used FreeCAD 1.1.4: integration 39/39, recovery 14/14 and the Settings/Draft
workflow 7/7. This does not certify the newly built EXE. Protection in arbitrary
external workbenches and per-view visibility remain deferred.
