# tiddl-elvigilante v1.5.6

## 🇬🇧 What's new

- **No more `(0001)` folders.** Year-only and year-month release dates from TIDAL
  are padded before parsing, so the real year is kept.
- **TIDAL "View all" artist URLs work** (resolved through the `artistId` query
  parameter, case-insensitive).
- **TIDAL's new slug-style URLs work.** Links such as
  `https://tidal.com/artist/ola-gjeilo/62159` and
  `https://tidal.com/artist/112/33005` are accepted for tracks, albums, videos
  and artists. Digit-only slugs are not mistaken for the id.
- **Duplicates downloaded once.** Resources that resolve to the same
  `(type, id)` are de-duplicated before dispatch, avoiding concurrent duplicate
  artist downloads.
- **Windows:** quieter shutdown (Proactor teardown noise silenced) and the cover
  is saved next to the audio.

## 🇪🇸 Novedades

- **Se acabaron las carpetas `(0001)`.** Las fechas de lanzamiento de TIDAL con
  solo año o año-mes se completan antes de interpretarse, y se conserva el año real.
- **Funcionan las URLs "Ver todo" de artista de TIDAL** (se resuelven con el
  parámetro `artistId`, sin distinguir mayúsculas).
- **Funcionan las nuevas URLs de TIDAL con slug.** Enlaces como
  `https://tidal.com/artist/ola-gjeilo/62159` y
  `https://tidal.com/artist/112/33005` se aceptan para canciones, álbumes,
  videos y artistas. Un slug solo numérico no se confunde con el id.
- **Duplicados se descargan una sola vez.** Los recursos que resuelven al mismo
  `(tipo, id)` se deduplican antes de despacharse, evitando descargas
  simultáneas duplicadas de un mismo artista.
- **Windows:** cierre más limpio (se silencia el ruido de Proactor) y la portada
  se guarda junto al audio.
