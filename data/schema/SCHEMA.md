# Generated-data contract (ETL ↔ app)

This is the frozen contract between `etl/` and `app/`. The app reads a
`DATA_DIR` (env var) with this exact layout; `data/fixtures/` (hand-authored,
Sorcerer only) and `data/generated/` (full ETL output) both conform to it.
Changing a shape here means touching both sides knowingly, in one commit.

## Layout

```
<DATA_DIR>/
├── meta.json                  # provenance + counts
├── affixes.json               # all rollable affixes, by id
├── uniques.json               # uniques + mythics, by id
├── aspects.json               # codex aspects, by id
├── tempers.json               # temper manuals (tier-collapsed), by family id
└── classes/<class>/
    ├── slots.json             # paper-doll slot config
    └── pools.json             # per-slot id lists into the shared dicts
```

## Ids

Entity ids are **d4data file stems** (e.g. `Helm_Unique_Generic_002`,
`AttackSpeed`, `Asp_Legendary_Sorc_004`), except temper manuals which use the
**recipe family name** (`temperingData.gbidRecipeFamily.name`, e.g.
`Sorc_Defensive_Cold`) since one manual = N tier files. Stems are stable per
game build, readable in URLs/goldens, and round-trip through `?b=` state.

`slot_id`s are app-defined stable strings (`helm`, `ring1`, `w_main`, …).
They appear in routes and serialized builds — never rename.

## Classes

Class lists use lowercase names from `etl.config.CLASS_ORDER`. `classes: null`
means "all classes". ⚠️ Open spike question: class-specific aspects/tempers
have ALL-ZERO `fAllowedForPlayerClass`/`usableByClass` arrays in d4data (live
observation), so class restriction for those comes from the filename
(`_Sorc_`, `Tempering_War_`…) until the spike finds a better field.

## Item labels (int enum, partial — `etl/labels.py` is the authority)

14=Armor(group) 15=Shield 16=Helm 17=Chest 19=Ring 23=Offhand(group,
provisional — appears wherever focus/totem rolls apply) 26=Amulet 28=Gloves
29=Boots 30=Pants 31=Focus; weapons: 1=Axe 2=Sword 3=Mace 6=Dagger 7=Polearm?
10=Bow 11=Crossbow 12=Wand 13=Staff 46=Scythe 47=Totem 61=Glaive
62=Quarterstaff 72=Flail; 0=any 8=1H(group) 9=2H(group).

## File shapes (JSON Schema in this directory is normative)

- **affixes.json** — `{<id>: {name, text, template_raw, labels[], classes}}`
  `text` is the rendered display line with values collapsed to "X"
  (`"+X% Attack Speed"`); `template_raw` is the untouched
  AttributeDescriptions template (null in fixtures).
- **uniques.json** — `{<id>: {name, item_type, rarity: "unique"|"mythic",
  classes, power_text, forced_affixes[] (display strings), icon_url}}`
- **aspects.json** — `{<id>: {name, desc, labels[], classes, icon_url}}`
- **tempers.json** — `{<family>: {name, category: Weapons|Offensive|Defensive|
  Utility|Mobility|Resource, classes, affixes: [{id, text}]}}`
  v0 collapses tiers; values shown are top tier.
- **classes/<class>/slots.json** — `{class, slots: [{slot_id, label, group:
  armor|jewelry|weapon|offhand, item_types[], two_hand_types[]?, locks?,
  locked_by?, base_icon_url?}]}`. A slot whose `locks` partner holds an item
  of a `two_hand_types` type derives the partner's OFFHAND_LOCKED state.
- **classes/<class>/pools.json** — `{<slot_id>: {rollable[], inherent[],
  uniques[], aspects[], tempers[]}}` — id lists into the shared dicts. Every
  id MUST exist in its dict (validate.py asserts referential integrity).
- **meta.json** — `{source: "fixture"|"etl", d4data_commit, build,
  generated_at, counts}`.
