# Kit de estudio (añadido en este fork)

Este fork añade ocho skills a awesome-gamedev-agent-skills para hacer juegos con Codex (o
cualquier agente compatible) usando lo que ya tienes: suscripciones, herramientas locales y
tu GPU. Las skills originales no se han tocado.

## Qué añade

| Skill | Para qué |
|---|---|
| [`studio-setup`](../skills/workflows/studio-setup/SKILL.md) | Configuración inicial: te pregunta qué servicios pagas, qué herramientas y modelos locales tienes, qué usar para cada tipo de asset y cuándo pedir permiso para gastar |
| [`studio-resources`](../skills/disciplines/studio-resources/SKILL.md) | Aplicar esa configuración a cada asset: servicio de pago, modelo local, biblioteca gratis o código |
| [`style-from-references`](../skills/disciplines/style-from-references/SKILL.md) | Sacar el estilo del juego de tus imágenes de referencia y comprobar assets contra él |
| [`asset-library-search`](../skills/disciplines/asset-library-search/SKILL.md) | Buscar assets gratis con licencia que permita vender, con su línea de crédito |
| [`process-3d-assets`](../skills/disciplines/process-3d-assets/SKILL.md) | Dejar un modelo 3D usable en el motor con Blender, sin presupuesto de polígonos fijo |
| [`game-playtest`](../skills/workflows/game-playtest/SKILL.md) | Jugar el juego con pasos guionizados y capturas: Godot, cualquier ejecutable y Unreal por MCP |
| [`release-check`](../skills/workflows/release-check/SKILL.md) | Claves olvidadas, licencias, créditos y lista de contenido hecho con IA antes de publicar |
| [`fresh-eyes-review`](../skills/workflows/fresh-eyes-review/SKILL.md) | Revisión independiente por otro agente: QA, dirección de arte o código |
| [`production-checkpoints`](../skills/workflows/production-checkpoints/SKILL.md) | Qué dejar decidido en cada fase antes de construir más: prueba de la cadena, idea, prototipo feo, personajes, presupuestos |

## Puesta en marcha con Codex

1. En la carpeta del juego, instala las skills desde este fork:

   ```bash
   npx skills add Voldwyce/awesome-gamedev-agent-skills
   ```

   Ese comando instala desde la rama por defecto (`main`). Mientras el kit esté solo en
   `develop`, clona el repo, cambia a `develop` y copia las carpetas de `skills/` y `router/`
   a `.agents/skills/` del juego, o fusiona `develop` en `main` antes.

2. Añade al `AGENTS.md` del juego la línea del router y, si quieres notas de campo, la segunda:

   ```markdown
   For any game-development task, load the `router` skill first and follow the skill it points to.
   When something fails or you learn a trick worth keeping, add a dated line to `docs/field-notes.md` and read that file before repeating a similar task.
   ```

3. Haz la configuración inicial una vez: escribe `$studio-setup` en Codex (o «run setup»). Te
   pregunta por rondas cortas qué servicios pagas, qué herramientas y modelos locales tienes,
   qué usar para cada tipo de asset y cuándo pedir permiso para gastar. Lo guarda en
   `~/.config/gamedev/studio-resources.md` (en Windows, `%APPDATA%\gamedev\`). Las claves
   de API no se escriben nunca: solo el nombre de la variable de entorno, y el agente
   comprueba si está puesta. Si no lo haces, te lo ofrecerá la primera vez que haga falta un
   asset. Para cambiar algo, vuelve a lanzarlo.

4. Lo que necesita cada skill:

   | Skill | Necesita |
   |---|---|
   | `process-3d-assets` | Blender en el PATH, o `--blender <ruta>` |
   | `game-playtest` (Godot) | Godot 4 en el PATH, o la variable `GODOT` |
   | `game-playtest` (ejecutables) | `pip install mss pynput` |
   | `style-from-references` | `pip install Pillow numpy` |
   | `asset-library-search` | Nada; claves gratis opcionales para Poly Pizza y Freesound |

## Unreal

El plugin de Epic para el editor es un servidor MCP estándar más una skill. En Codex se
conecta el servidor directamente; los pasos están en
[la referencia de Unreal](../skills/workflows/game-playtest/references/unreal.md).

## Pruebas

```bash
python scripts/validate-skills.py
python scripts/run-trigger-evals.py --check
python -m pytest -q
```

Las pruebas que arrancan Blender y Godot de verdad se saltan si no están instalados. Para
Godot, define `GODOT` con la ruta del ejecutable.

## Mantener el fork al día

```bash
git remote add upstream https://github.com/gamedev-skills/awesome-gamedev-agent-skills.git
git fetch upstream
git merge upstream/main
```

Los conflictos, si los hay, estarán en los archivos de catálogo: `README.md`, `router/`,
`.claude-plugin/marketplace.json` y `evals/triggers.json`.
