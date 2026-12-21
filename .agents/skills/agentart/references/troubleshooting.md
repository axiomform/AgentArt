# Environment and failures

- If the command is missing, look for a project pin or trusted AgentArt checkout
  and use its absolute `scripts/agentart.ps1` path. In a new terminal also check
  `~/.local/bin/agentart.ps1`. Use the repository's `DEVELOPMENT.md` for setup.
  When only local setup is appropriate, `./scripts/setup.ps1 -Local` prepares
  that checkout. An existing compatible executable can be supplied via
  `-BlenderPath`. Only user setup changes command and skill discovery.
- `doctor -Json` reports the required runtime and path. An explicit executable
  on doctor is a one-time override. Pass it again to `session build` or configure
  it in this checkout. The engine uses Blender's bundled Python.
- A failed build publishes no revision. Read `stage`, `diagnostics`, and `log`
  if present. On resuming use `last_attempt`. Repair the working source,
  settings or missing dependency before retrying. Leave manifests untouched.
  A failed inspection's report may identify invalid UVs, geometry or weights.
- On `busy`, wait for the writer and check status. If the draft changed during
  a build, compare its source with the frozen version before editing again.
  On a damaged snapshot inspect history for a healthy version and preserve
  unbuilt work with `restore -Backup`. Don't bypass verification.
