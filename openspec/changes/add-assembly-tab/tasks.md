## 1. Backend
- [x] 1.1 GEOMETRY-014 `sweep_blocker` (port + CadQuery adapter), tests first
- [x] 1.2 `src/assembly/plan.py`: order, direction, motion check, tools (ASSEMBLY-001..004)
- [x] 1.3 `GET .../assembly` route, cached per revision (ASSEMBLY-005)

## 2. Web
- [x] 2.1 API client/types, `assemblyScene`, `useAssemblyView`
- [x] 2.2 `AssemblyDock` (scrubber, step markers, step card), i18n
- [x] 2.3 `TopBar` tab state; `App` wiring; `Viewport` `extraOffsetsMm`

## 3. Verify
- [x] 3.1 pytest, vitest, tsc, eslint, `scripts/check_requirement_coverage.py --change add-assembly-tab`
- [ ] 3.2 Look at it in a browser (not done here: no browser in the sandbox)
- [ ] 3.3 Archive the change (`openspec-archive-change`) after review
