<!--
AI agents must read and follow this repository's AGENTS.md before creating or
editing an issue or PR. Preserve the full template, including its instructions,
formatting, field order and checklists. For inapplicable items, keep the original
text and explain why in a separate N/A note. Leave those boxes unchecked.

Use type(scope): summary for the PR title and every commit subject.
For breaking changes use type(scope)!: summary. Use the lowercase device package
for one appliance type, e.g. feat(ac): expose indoor CO₂. For shared work use the
component, e.g. fix(cloud): handle login timeouts. List affected device types and
any model or subtype limits in the summary.
-->

## Summary

<!-- What changed, why is it needed, and which appliance type/model is affected? -->

## Change type

<!-- Select every type that applies. -->

- [ ] Bug fix
- [ ] New appliance or feature
- [ ] Home Assistant entity or UI change
- [ ] Documentation, translation, tooling, or maintenance

## Related issues and pull requests

- `midea_ac_lan` issue: <!-- Use "Fixes #123", or N/A with a short reason. -->
- [`midea-lan`](https://github.com/wuwentao/midea-lan) issue/PR: <!-- Link, or N/A with a short reason. -->

## Protocol source

- Lua protocol file(s): <!-- Link the exact file(s) in https://github.com/wuwentao/midea-lua, or N/A with a short reason. -->
- [`midea-lua`](https://github.com/wuwentao/midea-lua) PR: <!-- Link if the required Lua file was not already present; otherwise N/A. -->

<!--
Device-protocol work normally starts with a Lua source in midea-lua, is
implemented and tested in midea-lan, and is then exposed as Home Assistant
entities here. Open and cross-link the applicable PRs.

While the related `midea-lan` lib PR is unmerged, the corresponding
`midea_ac_lan` integration PR may point the `midea-lan` requirement in
`custom_components/midea_ac_lan/manifest.json` at your fork/branch so integration
CI and end-to-end testing can run.
CI and local setup install the runtime requirement directly from manifest.json;
`pyproject.toml` and `uv.lock` only manage the development and test environment.
Do not change either file to test unreleased midea-lan work. Once the `midea-lan`
lib PR is merged, change the integration PR's manifest requirement to upstream
main:
"midea-lan@git+https://github.com/wuwentao/midea-lan.git@main". You may also
use upstream main from the start and wait for the lib PR to merge. Before this
integration PR is merged, its manifest must reference either upstream `main` or
a released `midea-lan` version; it must not retain a contributor fork/branch.
Maintainers periodically publish an integration release based on merged PRs:
they generate the changelog, update `manifest.json` to a released `midea-lan`
version containing the required library changes, and publish the `midea_ac_lan`
release.
-->

## Appliance and App / Cloud impact

- Appliance type/model:
- App / Cloud: <!-- Preserve the exact name, such as 美的美居 or SmartHome. -->
- User-visible behavior:

## Tests and verification

- Hardware/device verification:

## Documentation and translations

<!-- List updated docs/translations, or explain why none are required. Keep English and Simplified Chinese appliance docs aligned. -->

## Checklist

- [ ] The PR title and every commit subject include the device or component scope. I will preserve it when squashing for the changelog and release notes.
- [ ] I linked the exact `midea-lua` protocol source and related cross-repository PRs, or explained why they do not apply.
- [ ] I have updated the device attribute translations.
- [ ] I have added the new device attributes to the English and Chinese device documentation files.
- [ ] I will address actionable CodeRabbit comments, reply with test evidence, and resolve the conversations before merge.
- [ ] I linked the related `midea_ac_lan` issue, or explained why none applies.
- [ ] I linked the related `midea-lan` PR, or explained why none applies.
