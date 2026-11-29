const { AndroidConfig, withAndroidStyles } = require("@expo/config-plugins");

/**
 * Android 15 enforces a navigation-bar contrast scrim unless the app theme
 * opts out. Keep the system navigation surface aligned with the dark app
 * background and retain light three-button navigation controls.
 */
module.exports = function withAndroidNavigationBarContrast(config) {
  return withAndroidStyles(config, config => {
    let styles = config.modResults;
    const parent = AndroidConfig.Styles.getAppThemeGroup();
    const values = [
      ["android:navigationBarColor", "#0A1020"],
      ["android:windowLightNavigationBar", "false"],
      ["android:enforceNavigationBarContrast", "false"],
    ];

    for (const [name, value] of values) {
      styles = AndroidConfig.Styles.assignStylesValue(styles, {
        add: true,
        parent,
        name,
        value,
      });
    }

    config.modResults = styles;
    return config;
  });
};
