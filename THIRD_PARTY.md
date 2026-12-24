# Third-party components

- dbus-next 0.2.3: MIT; original copyright and license included in `py_modules/dbus_next-0.2.3.dist-info/LICENSE`.
- @decky/api 1.2.0 and @decky/ui 5.0.4: LGPL-2.1, according to package-lock.json.
- @decky/rollup 1.0.2: BSD-3-Clause, according to package-lock.json.
- react-icons 5.7.0: MIT, according to package-lock.json; individual icon sets may carry separate licenses.

The bundled @decky/api source and LGPL license are in third_party/decky-api. To rebuild with a modified library, run npm ci, replace node_modules/@decky/api/dist/index.js with the rebuilt module, run npm run build and replace dist/index.js in the plugin. Modification for personal use and reverse engineering for debugging such changes are permitted under the LGPL terms for the linked library. Decky supplies the UI at runtime. No license has been selected for the original plugin code.
