---
name: Monitor de nível · Córrego Segredo
description: Bench prototype that draws the water as a Portuguese-pavement wave field rising under a drawn ultrasonic sensor, and shows how a sensor reading becomes a warning.
colors:
  basalt: "#16181a"
  basalt-2: "#24272a"
  lime: "#efebe2"
  lime-2: "#f8f5ee"
  joint: "#d3cbba"
  joint-pale: "#e2dccf"
  ink: "#1c1d1f"
  body-ink: "#3c3a35"
  muted: "#565249"
  ochre: "#c98f2e"
  ochre-ink: "#85570f"
  red: "#b5402e"
  red-hot: "#f0644a"
  leaf: "#2f7a46"
  river: "#2f6f8f"
  water-light: "#cfe4ee"
  basalt-text-strong: "#e9e3d6"
  basalt-text: "#d8d2c4"
  basalt-text-soft: "#c9c3b6"
  basalt-text-dim: "#bdb6a8"
  state-normal-light: "#9fd6ad"
  state-attn-light: "#e8b75c"
  state-pre-light: "#ff9a6b"
typography:
  display:
    fontFamily: "Bahnschrift, DIN Alternate, Segoe UI, system-ui, sans-serif"
    fontSize: "clamp(44px, 6.4vw, 92px)"
    fontWeight: 700
    lineHeight: 0.95
    letterSpacing: "-0.01em"
    fontVariation: "\"wdth\" 80"
  numeral:
    fontFamily: "Bahnschrift, DIN Alternate, Segoe UI, system-ui, sans-serif"
    fontSize: "clamp(72px, 10vw, 148px)"
    fontWeight: 700
    lineHeight: 0.9
    fontFeature: "tnum"
    fontVariation: "\"wdth\" 75"
  chance:
    fontFamily: "Bahnschrift, DIN Alternate, Segoe UI, system-ui, sans-serif"
    fontSize: "clamp(56px, 8vw, 104px)"
    fontWeight: 700
    lineHeight: 0.9
    fontFeature: "tnum"
    fontVariation: "\"wdth\" 75"
  headline:
    fontFamily: "Bahnschrift, DIN Alternate, Segoe UI, system-ui, sans-serif"
    fontSize: "22px"
    fontWeight: 600
  title:
    fontFamily: "Bahnschrift, DIN Alternate, Segoe UI, system-ui, sans-serif"
    fontSize: "17px"
    fontWeight: 600
  value:
    fontFamily: "Bahnschrift, DIN Alternate, Segoe UI, system-ui, sans-serif"
    fontSize: "25px"
    fontWeight: 700
    lineHeight: 1.1
    fontFeature: "tnum"
  label:
    fontFamily: "Bahnschrift, DIN Alternate, Segoe UI, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 600
    lineHeight: 1
    letterSpacing: "0.02em"
    fontVariation: "\"wdth\" 78"
  body:
    fontFamily: "Segoe UI, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.5
  tag:
    fontFamily: "Segoe UI, system-ui, sans-serif"
    fontSize: "11px"
    fontWeight: 600
    lineHeight: 1
rounded:
  stone: "2px"
  tray: "3px"
spacing:
  joint: "6px"
  gap-row: "28px"
  block-pad: "22px 24px"
  gutter: "24px"
components:
  plaque:
    textColor: "{colors.lime}"
    typography: "{typography.label}"
    rounded: "{rounded.stone}"
    padding: "9px 12px"
  plaque-real:
    backgroundColor: "{colors.leaf}"
    textColor: "{colors.lime}"
  plaque-sim:
    backgroundColor: "{colors.lime}"
    textColor: "{colors.basalt}"
  plaque-stale:
    backgroundColor: "{colors.red}"
    textColor: "{colors.lime}"
  plaque-try:
    backgroundColor: "{colors.lime}"
    textColor: "{colors.basalt}"
    rounded: "{rounded.stone}"
    padding: "6px 9px"
  button-primary:
    backgroundColor: "{colors.basalt}"
    textColor: "{colors.lime}"
    rounded: "{rounded.stone}"
    padding: "10px 14px"
  button-primary-hover:
    backgroundColor: "{colors.basalt-2}"
  tray:
    backgroundColor: "{colors.joint}"
    rounded: "{rounded.tray}"
    padding: "{spacing.joint}"
  slab:
    backgroundColor: "{colors.lime-2}"
    textColor: "{colors.ink}"
    rounded: "{rounded.stone}"
    padding: "16px 14px"
  slab-ia:
    backgroundColor: "{colors.basalt}"
    textColor: "{colors.lime}"
  block:
    backgroundColor: "{colors.lime-2}"
    rounded: "{rounded.stone}"
    padding: "{spacing.block-pad}"
  block-tryit:
    backgroundColor: "{colors.basalt}"
    textColor: "{colors.lime}"
    rounded: "{rounded.stone}"
    padding: "{spacing.block-pad}"
  tag:
    backgroundColor: "{colors.joint-pale}"
    textColor: "{colors.body-ink}"
    typography: "{typography.tag}"
    rounded: "{rounded.stone}"
    padding: "3px 6px"
  tag-ia:
    backgroundColor: "{colors.ochre}"
    textColor: "{colors.basalt}"
  band-attn:
    backgroundColor: "{colors.ochre}"
    height: "10px"
  band-alert:
    backgroundColor: "{colors.red}"
    height: "10px"
  surface-tag:
    backgroundColor: "{colors.lime}"
    textColor: "{colors.basalt}"
    rounded: "{rounded.stone}"
    padding: "8px 12px 7px"
  countdown:
    backgroundColor: "{colors.red}"
    textColor: "{colors.lime}"
    rounded: "{rounded.stone}"
    padding: "8px 12px 7px"
  chart-tip:
    backgroundColor: "{colors.basalt}"
    textColor: "{colors.lime}"
    rounded: "{rounded.stone}"
    padding: "8px 10px"
---

# Design System: Monitor de nível · Córrego Segredo

## Overview

**Creative North Star: "Calçada de Ondas" (the water drawn on the city floor)**

The water level is not a gauge or a card; it is a field of Portuguese-pavement waves, near-black basalt and warm limestone, that rises and falls across the full width of the screen. Above the field hangs the instrument that measures it: a mounting beam holding a drawn HC-SR04, its ultrasound cone falling to the water, a technical-drawing dimension line giving the measured distance, and a limestone tag floating on the surface with the level. Above the stage, on the basalt, the state is set in huge condensed street-sign letters with one plain sentence of what to do; on the right, the level in centimetres as a large numeral. Ochre and red stone bands cross the wave field at the attention and alert thresholds, and a centimetre ruler stands at the right edge.

Below the hero the page becomes pavement: every piece of content is a stone slab set in a mortar tray (joint colour, 6px), never a floating card. One wide basalt block, "Experimente a IA", lets the reader drive the model with sliders and presets. The page closes with a strip of the same wave pattern as a seam above a basalt footer. Density is moderate and read up close on a laptop; one element carries the state at a time and everything else stays quiet.

Honesty is part of the visual system, not copy: only the model step carries the ochre "IA" tag, while thresholds are described as a fixed level limit and are never called IA; simulated data wears a SIMULAÇÃO plaque and the simulator wears "simulação na tela · não é leitura real"; a sensor fault reads "sem medida" and "sem eco", empties the water and sends the cone and dimension line to the bottom in red, instead of showing zero; and a disclaimer footer sits on basalt at the end of every page. Rejected: the white-card dashboard with a blue accent.

**Key Characteristics:**
- Two-stone world: basalt (#16181a) and limestone (#efebe2), with ochre and red reserved for thresholds and the IA mark, and river blue reserved for water and its measurement.
- The wave stage is the instrument: sensor, cone, dimension line and floating tag all track the water height continuously between readings.
- Every reading is visible as motion: five ultrasound pulses go down and echo back, a ripple marks the surface, the numeral tweens.
- Street-sign typography: Bahnschrift, condensed through the width axis for labels, state word and numerals; Segoe UI for reading text.
- Slabs in mortar trays, near-square corners (2-3px), no floating content stones.
- Honesty elements (IA tag, plaques, "sem medida", "sem eco", disclaimer) are components, not afterthoughts.

## Colors

A two-stone pavement palette, with signal stones, one water colour and a family of warm lights for text on basalt.

### Primary
- **Basalt** (basalt): the dark stone. Hero ground, the wave pattern's dark tiles, footer, buttons, slab numbers, the IA slab, the simulator block, the chart tooltip, threshold markers in charts.
- **Limestone** (lime): the light stone. Page ground, the wave pattern's light tiles, the water crest, the floating surface tag, the dimension line, the probe chip, text on basalt.

### Secondary
- **Ochre Stone** (ochre): the attention band, the "IA" tag, the "decidiu" marker and its 3px inset outline on the deciding slab, the simulator sliders' accent, text selection.
- **Signal Red** (red): the alert band and its label, the countdown chip, stale plaque, rising-pressure bars. **Hot Red** (red-hot) is the throb peak of the alert band, the ALERTA state word, the siren glow, the blinking sensor eyes and the dashed fault cone and dimension line.

### Tertiary
- **River Blue** (river): water data. The level line in the chart and its hover dot, the median ping, focus rings, the tint inside bubbles.
- **Water Light** (water-light): the hero level numeral, the slider readouts, the ultrasound cone and outgoing pulses. Water seen against basalt.
- **Leaf** (leaf): live-ESP32 plaque, NORMAL state text, good lead times, falling-pressure bars, the simulator meter below half the threshold.

### Neutral
- **Dressed Limestone** (lime-2): slab and block surfaces inside trays.
- **Mortar** (joint): tray backgrounds, the 6px joints, section-title tabs, list dividers. **Pale Mortar** (joint-pale): tag and source-chip ground, chart grid lines.
- **Ink** (ink): headings and values. **Body Ink** (body-ink): reading text, intros, slab explanations. **Worn Ink** (muted): metadata, slab headings, FAULT state, chart axis labels.
- **Basalt Shallow** (basalt-2): button hover, faulted IA slab, the simulator block's mortar outline.
- **Ochre Ink** (ochre-ink): ATTENTION text on limestone, where ochre itself is too light to read.

### Text on Basalt
A stepped family of warm lights, brightest for what to do, dimmest for notes: **Strong** (basalt-text-strong) for the action line and basis chips; **Standard** (basalt-text) for the level unit, IA-slab text, simulator labels and explanations, and the falha / sem dados state word; **Soft** (basalt-text-soft) for brand subtitle, empty plaque and footer; **Dim** (basalt-text-dim) for the lede, level note, stage hint and dimension sub-label. State words take a tinted light per level: **Normal** (state-normal-light), **Atenção** (state-attn-light), **Pré-alerta** (state-pre-light), and red-hot for alerta. The simulator verdict uses the same four.

### Mimics
Real-world objects keep their own colours and stay out of the palette: the HC-SR04 PCB (blue gradient #2f6c9c to #245683, silver transducers #b7bcc2 to #5b6167) and its beam (#3a3f44); the LEDs (#2fa85a, #e0b12e, #d63c2c); the phone (frame ground #dfe8ec, white bubbles); the serial monitor's terminal text (#d9e6d0 on basalt); the returning echo pulse (#f0e3b8).

### Named Rules
**The River Rule.** Blue is water. It appears on measured water data, the measuring beam and the focus ring, nowhere decorative.

**The Signal Stone Rule.** Ochre means attention or IA, and red means alert or fault. They are laid as bands, tags, chips and glows tied to a state; they never decorate a neutral surface.

**The Fixed Limit Rule.** Only the model wears the IA mark. Thresholds are a fixed level limit and are never labelled or coloured as IA.

## Typography

**Display Font:** Bahnschrift (with DIN Alternate, Segoe UI, system-ui), installed with Windows; no web fonts are loaded.
**Body Font:** Segoe UI (with system-ui).
**Mono:** Consolas, only in the serial monitor.

**Character:** Street-sign letters over plain reading text. Bahnschrift's width axis does the expressive work: condensed for labels and plaques, narrower still for the giant numerals.

### Hierarchy
- **Display** (700, clamp(44px, 6.4vw, 92px), 0.95, uppercase, "wdth" 80): the state word in the hero only, coloured by level. The simulator verdict uses the same voice at 26px.
- **Numeral** (700, clamp(72px, 10vw, 148px), 0.9, tabular, "wdth" 75): the hero level number. Without a valid measurement it shrinks to "sem medida" at "wdth" 90.
- **Chance** (700, clamp(56px, 8vw, 104px), 0.9, tabular, "wdth" 75): the simulator's alert chance. Stage chips use the same narrow numerals at smaller sizes: countdown 32px, surface tag 30px ("wdth" 78), dimension line 18px.
- **Headline** (600, 22px): section titles.
- **Title** (600, 17px): sub-titles and the technical-details summary.
- **Value** (700, 25px, tabular): the reading on each step slab; lead-time seconds use the same face at 18px, slider readouts at 22px.
- **Body** (400, 15px/1.5): reading text; intros at 14.5px/1.55 capped at 68ch; hero message at 20px/1.4, capped at 46ch.
- **Label** (600, 14px, 0.02em, uppercase, "wdth" 78): plaques, band labels, level unit, slab headings (15px, worn ink), slider labels (15px), chip captions (11px).
- **Tag** (Segoe UI 600, 11px, sentence case): the "IA", "decidiu" and source tags.

### Named Rules
**The Street-Sign Rule.** Uppercase belongs to condensed Bahnschrift labels, plaques, chip captions and the state word; reading text and tags stay in sentence case.

**The Tabular Rule.** Every live number (level, distances, seconds, pings, chance, countdown) uses tabular figures so values do not jitter between readings.

## Layout

A full-bleed basalt hero (topbar, state text left and level numeral right, then the wave stage at clamp(340px, 52vh, 500px)) over a centred main column (max 1240px, 24px gutters, 14px under 560px). The stage carries three variables: the water height, the reading interval that drives every glide, and the sensor's bottom edge (92px), from which the cone and dimension line start. The instrument stands on a vertical at 40% of the stage width (50% under 860px), with the dimension line 120px to its right and the surface tag at 64%. The step path overlaps the hero by 26px so the first tray sits on the water's edge.

The six step slabs form one tray in a single row of six with arrow wedges in the joints, wrapping to 3 columns under 1100px and 2 under 560px (arrows hidden at row ends). Content blocks are laid in pairs inside one tray (two columns, one under 860px) or as a wide block bounded by a 6px mortar outline; rows are spaced 28px apart. The simulator is a wide basalt block whose inside splits 1.1fr controls to 1fr result with a 28px gap, stacking under 860px. Under 860px the hero stacks, the level numeral drops to 72px inline with its unit, band labels move to the right, the surface tag and countdown move to the left edge, and the stage hint is hidden. The footer padding aligns its text with the main column.

### Named Rules
**The Mortar Rule.** Spacing between sibling stones is the 6px joint, and the joint is drawn in mortar colour, not left as empty page.

## Elevation & Depth

Flat pavement. Depth on the page comes from stone colour (basalt hero against limestone pavement) and from mortar joints, never from lifted cards. Shadows belong only to things that physically hang, float or glow: the beam and sensor hanging over the water, the tag floating on it, the dimension and probe chips reading over the moving texture, a transient chart tooltip, a lit LED, the phone's bubbles, and the state glows (siren, countdown call, blinking sensor eyes). A 1-2px text shadow keeps hero text and ruler numbers legible over the texture.

### Named Rules
**The Laid-Stone Rule.** Nothing on the pavement floats. A content surface that needs separation gets a joint or a darker stone, not a shadow; shadows are for objects in or over the water and for momentary overlays.

## Shapes

Near-square stone. Slabs, blocks, plaques, tags, buttons and every stage chip use 2px; trays and title tabs 3px. Section titles in the path sit on a mortar tab (rounded only at the top) that joins the tray below. Arrow wedges between slabs are clipped basalt triangles; the surface tag has an 8px pointer to the water. The wave tile (200x56) is the recurring silhouette: water body, avatar fill and the footer seam. The ultrasound cone is a clipped trapezoid (38%-62% at the top to full width at the water); the dimension line ends in 14px serifs, as in a technical drawing. Round shapes are reserved for real-world objects: the sensor (4px board, circular transducers), pulses (arcs), ripples and bubbles, LEDs, the chart's hover dot and the phone illustration (14px frame, asymmetric bubble corners 4px 12px 12px 12px).

## Components

### Plaques
Street-sign status plates in the topbar. Condensed uppercase label on a 1px translucent limestone border. Variants: live (leaf, "ao vivo · ESP32"), simulation (limestone on basalt, "simulação"), stale (red, "· parado" appended), none (outlined, soft grey text). The link plaque gains a 10% limestone wash on hover. A smaller limestone plaque (13px, 6px 9px) marks the simulator as on-screen only.

### Buttons
- **Shape:** squared stone (2px).
- **Primary:** basalt with limestone Bahnschrift 600 14px, 10px 14px padding; hover shifts to basalt shallow.
- **Ghost on basalt:** the simulator presets are transparent with a 40% limestone border, condensed, a 12% limestone wash on hover and a 1px press.
- **Focus:** the global 2px river-blue outline, 3px offset.

### Tags
Small Segoe UI chips (11px, 600). The ochre "IA" tag marks the model step and nothing else; "decidiu" (ochre) marks the step that set the current state; pale-mortar source chips label test runs.

### Slabs and Trays (signature)
Numbered step slabs (basalt 22px number square, condensed worn-ink heading, 25px tabular value, 13px explanation) in one mortar tray, with basalt arrow wedges in the joints. The IA slab is basalt. A faulted step darkens to #ece7dc with a muted value. The deciding step carries a 3px ochre inset outline and a "decidiu" tag. When the state changes the slabs light up in sequence (lift with a brightness flash, 0.7s, 0.12s stagger).

### Blocks
Content stones (lime-2, 22px 24px padding) inside a mortar pair tray or bounded by a 6px mortar outline. Inner lists (lead times, model card) use slightly darker limestone tiles (#f1ece2, #ece7dc; warning #f3e2c2).

### The Wave Stage (signature instrument)
The water is the wave tile filling from the bottom to the water height, which glides linearly over the reading interval, flowing sideways (22s loop; 6s in pré-alerta, 4s in alerta). A 16px wavy crest runs along the surface (3.2s loop) and bubbles rise inside the water (6s, 3s at risk). Attention and alert bands (10px) cross at their threshold heights with condensed labels; the alert band throbs to hot red in pré-alerta and alerta. A centimetre ruler marks the right edge.

The instrument: a beam across the top holds the drawn HC-SR04; its cone of water light falls to the surface and breathes (2.4s); the limestone dimension line, on a basalt chip, gives the measured mm; the limestone surface tag bobs on the water (3.2s) with the level. In pré-alerta a red countdown chip ("~N s até o alerta") sits above the alert band and calls outward (1.1s); the whole stage glows inward, soft orange in pré-alerta (1.6s) and red in alerta (1.1s). In falha or sem dados the water, crest and tag disappear, the cone and a dashed dimension line run red to the bottom labelled "sem eco", and the sensor's eyes blink red.

Every new reading fires five ultrasound pulses (110ms apart) from the sensor down to the surface; the first leaves a ripple and each returns as a pale echo. In falha the pulses fade on the way down and never return. On hover a dashed probe line follows the pointer with a limestone chip, "esta altura = X cm", naming the zone.

### Experimente a IA (signature)
A wide basalt block with a mortar-shallow outline: two range sliders (level, rise speed) with ochre accents and water-light readouts, preset ghost buttons, the chance as a giant narrow numeral, a 16px meter on #2c3034 with a limestone threshold tick and a fill that turns leaf, ochre or red with the chance, a condensed verdict in the state-word tints, and one plain explanation.

### Data Bars and Chart
Ping bars (20px) in pale river blue with the median in river; missing pings are dashed outlines labelled "sem eco", never empty bars. Contribution bars (14px) diverge from a basalt centre line, red up and leaf down. The water-line chart draws the level in river (3px), alert predictions as red triangles, threshold bands in ochre and red, and fault gaps as a dotted worn line, explained in an inline legend. On hover a basalt tooltip chip gives level, time, state and IA chance, and a limestone dot ringed in river marks the point.

### Honesty Elements
"sem medida" replaces any number the sensor cannot vouch for and "sem eco" names a missing echo; the SIMULAÇÃO plaque marks simulated data and the simulator plaque marks on-screen play; only the model carries the IA tag; a basalt footer under a wave seam states the prototype's limits.

### Motion
Glides follow the reading interval and are linear; settles use cubic-bezier(.16, 1, .3, 1). The level numeral tweens over 900ms (ease-out cubic). On a real state change the new state word is revealed by a bottom-up clip-path wipe, like water rising (0.65s). Under reduced motion the pulses become a single flash at the sensor; the wipe, bubbles, cone breathing, bob, countdown call, siren, band throb, LED blink, eye blink and slab lift stop; meaningful state colours stay.

## Do's and Don'ts

### Do:
- **Do** set every content piece as a slab in a mortar tray with 6px joints.
- **Do** keep blue for water data, the measuring beam and focus only.
- **Do** show a fault as "sem medida" with the water emptied and the cone reaching the bottom as "sem eco", never as 0 cm.
- **Do** mark only the model with the ochre "IA" tag, describe thresholds as a fixed level limit, and plaque simulated data and the simulator.
- **Do** move the water, cone, dimension line and surface tag together over the reading interval.
- **Do** keep state colours under reduced motion while stopping the motion itself.
- **Do** pair every state colour with its state word.

### Don't:
- **Don't** use floating white cards with drop shadows or a blue highlight accent.
- **Don't** step the water up tile by tile or lay a tessera grid over the wave field.
- **Don't** call or colour a threshold as IA.
- **Don't** use ochre or red as decoration outside thresholds, warnings, faults and the IA mark.
- **Don't** round stones beyond 3px; roundness is for the sensor, pulses, LEDs and the phone illustration.
- **Don't** load web fonts or CDN assets; Bahnschrift and Segoe UI come with the machine.

The older page `backend/static/index.html` ("Painel completo") is legacy and outside this system.
