# Component catalog (Storybook web preview)

This isolated development-only workspace uses Storybook React/Vite with React Native Web to render real components from `mobile/src/components`. Production mobile dependencies and Expo bundling remain unchanged. The catalog previews deterministic primary, secondary, danger, disabled, busy and accessible action controls; controlled form inputs; and long-header layout. No account, Firebase data, real phone number or authenticated backend is used.

```bash
npm ci --prefix audits/storybook
npm run build --prefix audits/storybook
# For an interactive local preview:
npm run start --prefix audits/storybook
```

The build creates `audit-reports/engineering/storybook/`. Serve it on a local HTTP server rather than opening the generated HTML from disk. This is a browser-based review aid, not on-device Storybook or native-layout/Android accessibility certification. The actual native regression and visual reference workflow remains separate.
