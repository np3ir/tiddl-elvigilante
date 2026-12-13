# tiddl-elvigilante v1.5.7

## 🇬🇧 What's new

- **Login fix.** Signing in no longer fails when TIDAL leaves out the Apple or
  Google account id, or sends the account dates as text (from upstream tiddl v3.4.3).
- **Pydantic v2.** The engine moved from the end-of-life Pydantic v1 to v2
  (`pydantic>=2.8,<3`). Your `auth.json` and `config.toml` keep working as they are.
  If you install tiddl into an environment that pins Pydantic v1, upgrade it to v2.
- **Leaner install.** Five unused dependencies were removed and the rest updated.

## 🇪🇸 Novedades

- **Arreglo del inicio de sesión.** Ya no falla cuando TIDAL omite el id de cuenta
  de Apple o Google, o envía las fechas de la cuenta como texto (tomado de tiddl
  upstream v3.4.3).
- **Pydantic v2.** El motor pasó de Pydantic v1 (sin soporte) a v2
  (`pydantic>=2.8,<3`). Tus `auth.json` y `config.toml` siguen funcionando igual.
  Si instalas tiddl en un entorno que fija Pydantic v1, actualízalo a v2.
- **Instalación más ligera.** Se quitaron cinco dependencias sin uso y se
  actualizaron las demás.
