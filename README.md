# ToolKeeper

ToolKeeper is a CEP panel for Adobe After Effects designed to streamline layer, keyframe, text, and audio workflows alongside the other Keeper extensions.

## Included Features

- **Layers:** Create Text, Adjustment, Solid, Null, Shape, Camera, and Light layers, plus Precomp, Precomp each, Decomp, Resize Precomps, Sort by In, Duplicate, and Reverse order.
- **Keyframes:** Fit, Invert, and Trim to Keyframes.
- **Other:** Center Face, Track Face, and Fix Bad Frames.
- **Text:** Split text, invert text, text style presets, and caption workflow tools.
- **Audio:** Beat markers, local audio captions, and Vocal Remover (vocals/background separation).

## Development

`jsx/hostscript.jsx` contains the After Effects ExtendScript host actions. The panel UI and logic live in `assets/panel.js`.

## Local Preview

```bash
cd "$HOME/Library/Application Support/Adobe/CEP/extensions/ToolKeeper"
python3 -m http.server 4174
```

Open: `http://localhost:4174`

Inside After Effects, the CEP bridge (`window.__adobe_cep__` / `window.cep`) is available and actions execute via `evalScript`.

## Releases and Updates

ToolKeeper releases are published to GitHub Releases. The installed panel checks the latest public GitHub release when it opens. If a newer release is available, it downloads the matching ZIP and starts the platform-specific installer. After installation, click **Finish** to reload the panel. Manual installers (`install-macos.command` and `install-windows.bat`) are also included in each release ZIP.

For a local development build, `assets/update-config.js` has `development: true`; release packaging sets this to `false` in the generated ZIP. The version link in the panel opens the [ToolKeeper releases page](https://github.com/morleyae/ToolKeeper/releases).

## ToolKeeper Dev

On macOS, install a separate development panel from the KeeperSuite monorepo without replacing the stable ToolKeeper installation:

```sh
python3 scripts/install-dev.py toolkeeper
```

This installs **ToolKeeper Dev** at `~/Library/Application Support/Adobe/CEP/extensions/ToolKeeperDev` with its own CEP extension ID and menu entry. Run the command again to update the Dev copy. It uses the `DEV` label and does not check or install stable GitHub releases. The dev installer is excluded from production release ZIPs.
