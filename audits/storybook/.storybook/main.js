import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const packageRoot = (name) => path.dirname(require.resolve(name + "/package.json"));

export default {
  framework: { name: "@storybook/react-vite", options: {} },
  // RN Flow syntax is not supported by react-docgen’s imported-value parser.
  // Keep rendering the actual components; declare story args explicitly.
  typescript: { reactDocgen: false },
  stories: ["../../../mobile/audit-stories/*.stories.jsx"],
  async viteFinal(config) {
    config.resolve = {
      ...config.resolve,
      // Preview actual RN components on the web. The production Expo resolver is unaffected.
      alias: [
        { find: /^react-native$/, replacement: packageRoot("react-native-web") },
        { find: "react", replacement: packageRoot("react") },
        { find: "react-dom", replacement: packageRoot("react-dom") },
        ...((Array.isArray(config.resolve?.alias)) ? config.resolve.alias :
          Object.entries(config.resolve?.alias ?? {}).map(([find, replacement]) => ({ find, replacement }))),
      ],
      dedupe: ["react", "react-dom"],
    };
    return config;
  },
};
