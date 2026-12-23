// Onshape checks the platform before contacting the local 3D mouse driver.
if (navigator.platform.startsWith("Linux")) {
  Object.defineProperty(navigator, "platform", {get: () => "Win32", configurable: true});
}
