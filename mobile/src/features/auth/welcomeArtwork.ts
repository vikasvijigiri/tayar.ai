// Original decorative crops from approved 01-welcome.png (SHA-256 c2341530ebd0c72fecc47400dcdf2ab0ef11d8c352d9970dd53f952904d6444f).
// Bundled asset IDs keep the artwork out of the JS string payload; labels and controls remain native.
export const welcomeArtwork = {
  brandHero: require("./assets/brandHero.jpg"),
  primaryGradient: require("./assets/primaryGradient.jpg"),
  verified: require("./assets/verified.jpg"),
  revision: require("./assets/revision.jpg"),
  progress: require("./assets/progress.jpg"),
  google: require("./assets/google.png"),
  shield: require("./assets/shield.png"),
  people: require("./assets/people.png"),
  lock: require("./assets/lock.png"),
  // Original wave and clean background strips; the accessible footer labels remain live native text.
  footerBackground: require("./assets/footerBackground.jpg"),
  titleSpark: require("./assets/titleSpark.png"),
  buttonSpark: require("./assets/buttonSpark.png"),
} as const;
