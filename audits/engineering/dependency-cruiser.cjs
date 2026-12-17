module.exports = { forbidden: [
 { name: "no-cycles", severity: "error", from: {}, to: { circular: true } },
 { name: "domain-no-ui", severity: "error", from: {path: "^mobile/src/domain/"}, to: {path: "^mobile/src/(features|components)/"} },
 { name: "no-unresolved", severity: "warn", from: {}, to: {couldNotResolve: true} }
], options: { doNotFollow: { path: "node_modules" }, tsPreCompilationDeps: true, tsConfig: {fileName:"mobile/tsconfig.json"} } };
