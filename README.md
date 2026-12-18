# Emulsion Studio

A GPU photo editor that runs in the browser. It does RAW processing, smart masks, object removal, presets and film looks.

- **Desktop:** https://jbinc7.github.io/EmulsionStudio7/
- **Mobile:** https://jbinc7.github.io/EmulsionStudio7/mobile/

Phones that open the desktop link are sent to the mobile version automatically. To force the desktop version, add `?desktop=1` to the link. Both versions share one photo library on the same device, and both can be installed as apps that work offline.

## How it's built

`build/source.html` is the app as it's developed in Claude. `build/build.py` turns it into the two site versions:

```
python3 build/build.py build/source.html libraw-0221.wasm icons <output folder>
```

© 2026 JBinc. All rights reserved.
