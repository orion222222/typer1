# FluxTube

A renamed copy of [TypeType](https://github.com/TypeType-Video/TypeType) that updates itself.

Nothing of TypeType's code is stored here. `upstream.json` names one TypeType release; the Docker build downloads that
release, renames it with `scripts/rebrand.mjs`, puts the pictures from `brand/` in place, and `serve.py` serves the result.

## Updates

`.github/workflows/update.yml` looks for a new stable TypeType release every six hours. When there is one, it builds and
checks FluxTube from it, then commits the new version to `upstream.json`, and the host rebuilds from that commit. If the
build or the check fails, nothing is committed and the version that is online stays. To update right away, run the
workflow by hand from the Actions tab.

## Your own changes

- Logo and icons: replace the files in `brand/`, keeping their names.
- Name and wording: `scripts/rebrand.mjs`.

## Run it

```sh
docker build -t fluxtube . && docker run -p 8080:8080 fluxtube
```

Searches, streams and accounts come from a TypeType server. By default that is the public one, `watch.typetype.video`.
Set `FLUXTUBE_API` to the web address of [your own](https://typetype-video.github.io/Docs-TypeType/self-hosting/quick-start)
to use that instead.

## License

TypeType's web app is © Priveetee under the MIT License, kept in [LICENSE-TYPETYPE](LICENSE-TYPETYPE) and served at
`/TYPETYPE_LICENSE.txt`. FluxTube is not made or endorsed by the TypeType project.
