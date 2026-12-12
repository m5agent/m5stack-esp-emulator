# Device picker thumbnails

144 px WebP assets for the device picker. The generator scales the approved local reference photos and renders the remaining controllers from the pinned [model library](../../vendor/m5stack-models/LICENSE). [The manifest](manifest.json) records the source file, pinned model commit, dimensions, byte size and SHA-256. Model-derived images depict the unpowered visual models.

From the repository root with Node 22:

```sh
npm ci --prefix platform/tests
npm exec --prefix platform/tests -- playwright install chromium
node platform/tools/render_device_thumbnails.mjs
```

The generator uses the Chromium revision in the test lockfile with SwiftShader and a transparent background. Pass a separate output directory as the first argument to regenerate there and compare the results. The generator limits each WebP to 20 KiB and the full set to 1 MiB. When a device has neither a local reference photo nor a model, its card uses the device icon.
