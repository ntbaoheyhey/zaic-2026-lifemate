# Proposed S1 cleanup; not authorized

Remove exactly three obsolete S1 image objects, their two exited CPU3 containers, and eight listed S1 build-cache records. Then reclaim already-free Docker VM blocks. Estimated22.806GB (about21.24GiB), not guaranteed. Keep c720/S2/runtime images, unrelated caches and all host archives, weights, sources, data and results. No broad prune, force image removal, volume removal or host file deletion.

Exact plan: `plan.json`; execution requires new user approval bound to its SHA256.

- lifemate:v24-s1-c21-013-f5c1646-wplall-e4-payloadfix — sha256:1e27c92631eecb347e286231973064621c15fab9a630959b3516bc541ab2c95e
- lifemate:v24-s1-c21-013-f5c1646-wplall-e4 — sha256:01e1933416b5ee55688c72cb0bf7de186437252054e9cb6c0023770ef43f54cb
- lifemate-runtime:v24-s1-c21-013-package-cache — sha256:ef1bd80f0ef676ccbaee14b97a975bb7472a002c907f0e71b8484f06ce98a3ee

- Container 10646b9670572c1a540c3ddd47ec6803ba23a4297b6af3e934367788eac3d652
- Container ae6946cab0547760039f09cf8add321738305765ca18c02a726eb3d55c754f3f

- Cache 2gtuzx43k6ovja559bdxvbhht
- Cache q6w3rjrms4dibkfafx1nnp11u
- Cache wfc9v8ttl6l1a4iwi3s66npeq
- Cache m5d5c02q1x2ahg0h3kml82lxi
- Cache w9gavfz8y4me4hy56htw7ubll
- Cache x38j3yaqbpzg60476db72z9nk
- Cache o7fj4v3jz772evpc1mplxn5gr
- Cache fyfa2uk1vqoljmnqhgsth4st9
