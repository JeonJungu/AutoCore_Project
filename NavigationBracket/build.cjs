const { mkdir, readFile, writeFile } = require('node:fs/promises');
const path = require('node:path');
const startOpenCascade = require('replicad-opencascadejs');
const cad = require('replicad');
const dimensions = require('./dimensions.json');

const { bezel, lcd, carrier, pi, driver } = dimensions;
const output = path.join(__dirname, 'models');
const cutAllowance = 0.05;
const bezelBack = -bezel.thickness;
const lcdFront = -lcd.retainingLip - lcd.frontGasketCompressed;
const lcdBack = lcdFront - lcd.thickness;
const clipSeat = lcdBack - lcd.rearPadCompressed;
const clipDepth = 3.2;
const carrierFace = -bezel.carrierBossDepth - carrier.spacerLength;
const carrierBack = carrierFace - carrier.thickness;
const piFace = carrierBack - carrier.pcbSpacerLength;
const piBack = piFace - pi.boardThickness;
const driverBack = carrierFace + carrier.pcbSpacerLength;
const driverFace = driverBack + driver.boardThickness;

const corners = (x, y) => [[-x, -y], [-x, y], [x, -y], [x, y]];
const carrierHoles = corners(carrier.bossSpanX / 2, carrier.bossSpanY / 2);
const clipAxisX = lcd.pocketWidth / 2 + 7;
const clipHoles = corners(clipAxisX, 16);
const adapterHoles = corners(91, 13);
const piHoles = [pi.centerX - pi.width / 2 + pi.holeOffsetLeft,
  pi.centerX - pi.width / 2 + pi.holeOffsetLeft + pi.holePitchX]
  .flatMap((x) => [-pi.holePitchY / 2, pi.holePitchY / 2].map((y) => [x, y]));
const driverHoles = corners(driver.holePitchX / 2, driver.holePitchY / 2);

function roundedPrism(width, height, radius, x, y, back, front) {
  return cad.drawRoundedRectangle(width, height, radius)
    .sketchOnPlane('XY', back).extrude(front - back).translate([x, y, 0]);
}

function cylinder(diameter, x, y, back, front) {
  return cad.drawCircle(diameter / 2)
    .sketchOnPlane('XY', back).extrude(front - back).translate([x, y, 0]);
}

function bore(shape, locations, diameter, back, front) {
  return locations.reduce(
    (part, [x, y]) => part.cut(cylinder(diameter, x, y, back, front)), shape
  );
}

function faceOutline() {
  // Smoothed perimeter traced from the red marks projected onto the scan.
  // Coordinates in the curves are normalized to the outline before scaling.
  const p = (x, y) => [x * bezel.width / 218, y * bezel.height / 79.2];
  return cad.draw(p(-108.8, 22.8))
    .cubicBezierCurveTo(p(-102.8, 34.2), p(-108.5, 31), p(-107, 33.7))
    .cubicBezierCurveTo(p(-61, 39.6), p(-88, 36.1), p(-73, 39.6))
    .lineTo(p(61, 39.6))
    .cubicBezierCurveTo(p(102.8, 35.3), p(79, 39.6), p(95, 36.7))
    .cubicBezierCurveTo(p(108.4, 26), p(107.4, 34.5), p(108, 31))
    .cubicBezierCurveTo(p(108.6, -27.5), p(110, 9), p(108.8, -12))
    .cubicBezierCurveTo(p(102.6, -34.1), p(108.5, -31), p(107.1, -33.2))
    .cubicBezierCurveTo(p(61, -39.6), p(91, -37), p(75, -39.6))
    .lineTo(p(-61, -39.6))
    .cubicBezierCurveTo(p(-102.7, -35), p(-79, -39.6), p(-95, -36.7))
    .cubicBezierCurveTo(p(-108.4, -28.5), p(-106.2, -34.2), p(-108.2, -32))
    .cubicBezierCurveTo(p(-108.8, 22.8), p(-109.3, -12), p(-109.4, 10))
    .close();
}

function makeBezel() {
  let face = faceOutline().sketchOnPlane('XY', bezelBack).extrude(bezel.thickness);
  const window = roundedPrism(lcd.windowWidth, lcd.windowHeight, 0.75, 0, lcd.windowOffsetY,
    bezelBack - cutAllowance, cutAllowance);
  const pocket = roundedPrism(lcd.pocketWidth, lcd.pocketHeight, 0.35, 0, 0,
    bezelBack - cutAllowance, -lcd.retainingLip);
  face = face.cut(window).cut(pocket);

  for (const [side, y] of clipHoles) {
    face = face.fuse(cylinder(9, side, y, clipSeat, bezelBack + cutAllowance));
  }
  for (const [x, y] of carrierHoles) {
    face = face.fuse(cylinder(8.5, x, y, -bezel.carrierBossDepth, bezelBack + cutAllowance));
  }
  for (const [x, y] of adapterHoles) {
    face = face.fuse(cylinder(11, x, y, -bezel.vehicleAdapterBossDepth, bezelBack + cutAllowance));
  }
  face = bore(face, clipHoles, 4.1, clipSeat - cutAllowance, -1.2);
  face = bore(face, carrierHoles, 4.1, -bezel.carrierBossDepth - cutAllowance, -2.0);
  return bore(face, adapterHoles, 5.25, -bezel.vehicleAdapterBossDepth - cutAllowance, -2.2);
}

function makeClip(side) {
  const overlayOnPanel = 2.4;
  const inner = lcd.width / 2 - overlayOnPanel;
  const outer = clipAxisX + 4.7;
  const bar = roundedPrism(outer - inner, 42, 2.3, side * (outer + inner) / 2, 0,
    clipSeat - clipDepth, clipSeat);
  return bore(bar, [[side * clipAxisX, -16], [side * clipAxisX, 16]], 3.4,
    clipSeat - clipDepth - cutAllowance, clipSeat + cutAllowance);
}

function makeCarrier() {
  let plate = roundedPrism(carrier.width, carrier.height, 4.2, 0, 0, carrierBack, carrierFace);
  const back = carrierBack - cutAllowance;
  const front = carrierFace + cutAllowance;
  for (const [width, height, x] of [[52, 36, 0], [16, 37, -52], [16, 37, 52]]) {
    plate = plate.cut(roundedPrism(width, height, 3, x, 0, back, front));
  }
  plate = bore(plate, carrierHoles, 3.4, back, front);
  plate = bore(plate, piHoles, pi.plateHoleDiameter, back, front);
  for (const [x, y] of driverHoles) {
    plate = plate.cut(roundedPrism(driver.slotWidth, driver.slotHeight, 1.99, x, y, back, front));
  }
  return plate;
}

function withSpacers(locations, diameter, hole, back, front) {
  return locations.map(([x, y]) => {
    const shape = cylinder(diameter, x, y, back, front);
    return bore(shape, [[x, y]], hole, back - cutAllowance, front + cutAllowance);
  });
}

function electronics() {
  const panel = roundedPrism(lcd.width, lcd.height, 0.3, 0, 0, lcdBack, lcdFront);
  const piPcb = bore(roundedPrism(pi.width, pi.height, 3, pi.centerX, 0, piBack, piFace),
    piHoles, 2.7, piBack - cutAllowance, piFace + cutAllowance);
  const driverPcb = bore(roundedPrism(driver.width, driver.height, 1, 0, 0, driverBack, driverFace),
    driverHoles, 3, driverBack - cutAllowance, driverFace + cutAllowance);
  const piConnectors = cad.makeCompound([
    roundedPrism(16.2, 15.8, 0.7, 46, -17, piBack - pi.componentHeight, piBack),
    roundedPrism(15.4, 14, 0.6, 47, -0.7, piBack - 15.9, piBack),
    roundedPrism(15.4, 14, 0.6, 47, 16, piBack - 15.9, piBack),
    roundedPrism(52, 5, 0.7, -1.8, 22.9, piBack - 8.5, piBack),
    roundedPrism(15.5, 15.5, 0.5, -2, 1.8, piBack - 3.6, piBack)
  ]);
  const driverConnectors = cad.makeCompound([
    roundedPrism(15, 15, 0.5, 35, 8, driverFace, driverFace + 11),
    roundedPrism(6, 16, 0.5, 38, -16, driverFace, driverFace + 6),
    roundedPrism(28, 15, 0.5, 10, 23, driverFace, driverFace + driver.componentHeight),
    roundedPrism(8, 10, 0.5, -32, 24, driverFace, driverFace + 11.5)
  ]);
  return [
    { name: 'LCD panel - reference', shape: panel, color: '#111a23' },
    { name: 'Raspberry Pi 4B PCB - reference', shape: piPcb, color: '#41764a' },
    { name: 'Pi components - envelopes', shape: piConnectors, color: '#9ba5ab' },
    { name: 'HDMI driver PCB - verify board revision', shape: driverPcb, color: '#285f87' },
    { name: 'HDMI driver connectors - envelopes', shape: driverConnectors, color: '#9ba5ab' }
  ];
}

function assertSolid(oc, name, shape) {
  const check = new oc.BRepCheck_Analyzer(shape.wrapped, true, false, false);
  const volume = cad.measureVolume(shape);
  const valid = check.IsValid();
  check.delete();
  if (!valid || !Number.isFinite(volume) || volume <= 0) {
    throw new Error(`${name} failed the solid check`);
  }
  return volume;
}

async function saveBlob(filename, blob) {
  await writeFile(path.join(output, filename), Buffer.from(await blob.arrayBuffer()));
}

async function main() {
  const oc = await startOpenCascade();
  cad.setOC(oc);
  await mkdir(output, { recursive: true });
  const printed = [
    { name: 'Scan-fit bezel', file: 'bezel-fit', shape: makeBezel(), color: '#343e49' },
    { name: 'Left LCD retainer', file: 'lcd-retainer-left', shape: makeClip(-1), color: '#71869c' },
    { name: 'Right LCD retainer', file: 'lcd-retainer-right', shape: makeClip(1), color: '#71869c' },
    { name: 'Pi and HDMI carrier', file: 'electronics-carrier', shape: makeCarrier(), color: '#55677a' }
  ];
  const hardware = [
    { name: 'Four 30 mm M3 carrier spacers', color: '#b6a178',
      shape: cad.makeCompound(withSpacers(carrierHoles, 6, 3, carrierFace, -bezel.carrierBossDepth)) },
    { name: 'Four M2.5 Pi standoffs', color: '#b6a178',
      shape: cad.makeCompound(withSpacers(piHoles, 5, 2.5, piFace, carrierBack)) },
    { name: 'Four M3 HDMI standoffs', color: '#b6a178',
      shape: cad.makeCompound(withSpacers(driverHoles, 5.5, 3, carrierFace, driverBack)) }
  ];
  const references = electronics();
  const assembly = [...printed, ...hardware, ...references];
  for (const part of printed) {
    const volume = assertSolid(oc, part.name, part.shape);
    const [low, high] = part.shape.boundingBox.bounds;
    console.log(part.name, 'mm:', high.map((h, index) => (h - low[index]).toFixed(2)), 'volume:', volume.toFixed(1));
    const forPrinting = part.shape.clone();
    const bedShape = part === printed[0]
      ? forPrinting.rotate(180, [0, 0, 0], [1, 0, 0])
      : forPrinting.translateZ(-low[2]);
    await saveBlob(`${part.file}.stl`, bedShape.blobSTL({
      binary: true, tolerance: 0.05, angularTolerance: 0.15
    }));
  }
  for (const [i, left] of printed.entries()) {
    for (const right of [...printed.slice(i + 1), ...references]) {
      const intersection = left.shape.intersect(right.shape);
      const overlap = cad.measureVolume(intersection);
      intersection.delete();
      if (overlap > 0.02) {
        throw new Error(`${left.name} intersects ${right.name} by ${overlap.toFixed(2)} mm³`);
      }
    }
  }
  const stepName = 'navigation-bracket-v0.1.step';
  await saveBlob(stepName, cad.exportSTEP(assembly, { unit: 'mm', modelUnit: 'mm' }));
  const imported = await cad.importSTEP(new Blob([await readFile(path.join(output, stepName))]));
  assertSolid(oc, 'Reloaded STEP assembly', imported);
  console.log('Assembly maximum rear depth without cables: ', (pi.componentHeight - piBack).toFixed(1), 'mm');

  if (process.env.BRACKET_PREVIEW_MESH) {
    const meshes = assembly.map(({ name, shape, color }) => ({
      name, color, ...shape.mesh({ tolerance: 0.15, angularTolerance: 0.25 })
    }));
    await writeFile(process.env.BRACKET_PREVIEW_MESH, JSON.stringify(meshes));
  }
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
