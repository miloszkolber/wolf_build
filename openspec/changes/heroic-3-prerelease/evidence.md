# Evidence

## Beta 3

Reviewed [beta 3](https://github.com/Heroic-Games-Launcher/HeroicGamesLauncher/releases/tag/v3.0.0-beta.3) at `f2fc3e3ce294c1d9adfa4b810de5dd558e969342`. The release adds Humble support. Comparing both source archives showed no change in `src/backend/migration`, `cloud_saves` or `save_sync.ts`. The only `config.ts` change adds the disabled Humble affiliate default. The beta 2 rollback limits still apply. Verified a new private backup of the stopped home before publication.

`src/backend/main.ts` calls the updater when `defaultSettings.checkForUpdatesOnStartup` is true. `updater.ts` then presents a native dialog for unsupported packages when a release is available. The non-root launch step sets this key to false before starting Heroic. The regression fixture checks fresh and existing profiles, preservation of unrelated settings, no rewrite on a second launch and refusal to overwrite malformed JSON.

## Beta 2

[Candidate CI](https://github.com/miloszkolber/wolf_build/actions/runs/48400895726) passed on `611efc6` with reviewed beta input identity `59eceb098fea0ad94db5f8a4c89a4a5f4cd071338fbbbf223f8807d3488d3957`. The image was not published. The SBOM and vulnerability report showed zero high or critical findings, and the headless checks did not access existing state.

Reviewed upstream `src/backend/launcher.ts`, `src/backend/save_sync.ts` and `src/backend/cloud_saves/{migrate,save_path_migrations}.ts` at `d68fa49bf6b213cab65b22e1738cc4723906d790`. Launch with online auto-sync can persist path detection metadata, copy missing saves into a newly detected directory and request cloud synchronization. Existing usable paths are initially marked custom and preserved. The ten upstream migration helper tests passed in the sandbox with disposable directories, including preserving existing destination files. This is not a full existing-profile or cloud-sync rollback test. Image rollback alone cannot undo cloud transfers or profile edits.

The operator approved proceeding with normal sync behavior after a private backup. A complete copy of the stopped Heroic home was verified before publication and rechecked at cutover. [Default-channel CI](https://github.com/miloszkolber/wolf_build/actions/runs/48410577489) passed, publishing `486d55f7821ee3d0` and `latest` at `sha256:a5d5600cc54fc792426c332522966f124961dc9c545877157dc502fe487652ef`. The exact image's package inventory, input label, launcher payload and isolated UID/GID checks matched expectations. The local tag advanced while Wolf was idle. No live session or cloud migration was triggered as a test.
