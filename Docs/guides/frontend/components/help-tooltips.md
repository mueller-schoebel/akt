# Help Tooltips

`HelpTooltip` (`@components/HelpTooltip`) is the single way to attach contextual help to the UI.
Do not hand-roll `Tooltip`/`Popover` for help text.

## Behaviour

| Device (`(pointer: coarse)`, never screen width) | With a child element                            | Without a child (info icon) |
| ------------------------------------------------ | ----------------------------------------------- | --------------------------- |
| Mouse / trackpad                                 | Tooltip on hover **and** keyboard focus         | Tooltip on hover and focus  |
| Touch                                            | Child unchanged (tap runs the action), labelled | Popover opens on tap        |

- `Escape` closes the open tooltip/popover; focus stays where it was.
- Screen readers get the text via `aria-label` (child mode) or `aria-describedby` to a visually
  hidden node (info icon). The info icon's keyboard focus ring uses a colour token.
- The pointer type is re-evaluated when it changes (`useCoarsePointer`).

## Selection rule

| Element                                                                | Tooltip                                     |
| ---------------------------------------------------------------------- | ------------------------------------------- |
| Icon-only button (especially row actions in `EntityList`)              | **Mandatory**                               |
| Form field whose purpose or format needs explaining                    | **Mandatory** (info icon next to the label) |
| Status display (tag, badge, colour, icon) that is not self-explanatory | **Mandatory**                               |
| Button with a self-explanatory text label                              | **Never**                                   |

## i18n convention

Keys live in both `shared.de.json` and `shared.en.json` as `help.<screen>.<element>`
(camelCase segments, e.g. `help.entityList.edit`, `help.tickets.showQr`). Pass them as literals so
the checks can see them:

- `npm run lint:i18n` fails on a `helpKey` that is missing in `shared.de.json` (or unused keys).
- `src/shared/i18n/helpKeys/helpKeys.test.ts` fails on a `helpKey` that is malformed or missing in
  either locale.

For already-translated or dynamic text use `text` instead of `helpKey` (it is not key-checked).

## EntityList

`EntityList` applies the component centrally: the built-in edit/delete icons use
`help.entityList.edit|delete`, and every **labelled** icon-only `Button` (`aria-label` or `title`)
returned by `additionalActions` (also inside `Space`, fragments and `Popconfirm`) is wrapped
automatically. Give custom icon-only actions an `aria-label`; unlabelled ones get no tooltip.

## Usage

```tsx
/** Row action explained by a help tooltip. */
<HelpTooltip helpKey="help.tickets.showQr">
  <Button type="text" icon={<QrcodeOutlined />} onClick={() => open(record)} />
</HelpTooltip>

/** Form field explanation as a standalone info icon. */
<Form.Item label={<>{t('year.label')} <HelpTooltip helpKey="help.year.label" /></>}>
```

With a `Popconfirm`, put `HelpTooltip` outside and give the button its own `aria-label`:
`<HelpTooltip …><Popconfirm …><Button aria-label=… /></Popconfirm></HelpTooltip>`. The other way
round the click never reaches the `Popconfirm`, because `HelpTooltip` does not pass on injected props.
