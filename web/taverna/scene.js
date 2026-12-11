import * as THREE from "./vendor/three.module.min.js";

const stage = document.querySelector("#stage");
const maraMarker = document.querySelector("#marker");
const restMarker = document.querySelector("#rest-marker");

export function buildScene(onPosition) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.7));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.28;
  stage.append(renderer.domElement);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(39, 1, .1, 70);
  const focus = new THREE.Vector3(0, .95, -.55);
  const solids = [];
  const palette = new Map();
  function material(color) {
    if (!palette.has(color)) palette.set(color, new THREE.MeshStandardMaterial({ color, roughness: .95, flatShading: true }));
    return palette.get(color);
  }
  function mesh(geometry, color, x, y, z, parent = scene) {
    const object = new THREE.Mesh(geometry, material(color));
    object.position.set(x, y, z);
    object.castShadow = true;
    object.receiveShadow = true;
    parent.add(object);
    return object;
  }
  function box(x, y, z, w, h, d, color, parent) {
    return mesh(new THREE.BoxGeometry(w, h, d), color, x, y, z, parent);
  }
  function cylinder(x, y, z, top, bottom, h, color, parent, sides = 8) {
    return mesh(new THREE.CylinderGeometry(top, bottom, h, sides), color, x, y, z, parent);
  }
  function block(x, z, w, d) {
    solids.push({ x, z, w: w / 2 + .24, d: d / 2 + .24 });
  }
  const wood = 0x5a3025;
  const dark = 0x38201d;
  const timber = 0x793e27;
  const gold = 0xd2a160;
  const hearth = 0x594e54;
  const floorColors = [0x703e2c, 0x85472d, 0x784630, 0x8c5338, 0x65402f];
  box(0, -.28, 0, 10.7, .52, 9.4, dark);
  for (let z = 0; z < 18; z++) {
    const pattern = z % 2 ? [-5.2, -3.3, -.7, 1.9, 4.1, 5.2] : [-5.2, -2.8, -.1, 2.7, 5.2];
    for (let i = 0; i < pattern.length - 1; i++) {
      const a = pattern[i], b = pattern[i + 1];
      box((a + b) / 2, -.025, z * .51 - 4.34, b - a - .025, .09, .487, floorColors[(i * 7 + z * 3) % 5]);
    }
  }
  box(0, 1.82, -4.57, 10.6, 3.65, .26, 0x917265);
  box(-5.18, 1.82, -.12, .26, 3.65, 9.1, 0x866659);
  for (const y of [.24, 1.22, 3.58]) {
    box(0, y, -4.39, 10.6, .2, .2, wood);
    box(-5, y, -.12, .2, .2, 9.1, wood);
  }
  for (const x of [-5, -3.28, -.76, 1.86, 5.12]) {
    box(x, 1.82, -4.36, .22, 3.65, .23, timber);
  }
  for (const z of [-2.46, .33, 3.95]) box(-5, 1.81, z, .22, 3.62, .22, timber);
  for (const x of [-4.2, .58]) {
    box(x, 2.69, -4.38, 1.16, 1.15, .17, dark);
    box(x, 2.69, -4.27, .94, .94, .06, 0x5b93a2);
    const glass = scene.children.at(-1);
    glass.material = new THREE.MeshStandardMaterial({ color: 0x5b93a2, emissive: 0x336685, emissiveIntensity: .7 });
    box(x, 2.69, -4.21, .075, .96, .08, wood);
    box(x, 2.7, -4.21, 1, .075, .08, wood);
    box(x, 2.15, -4.2, 1.28, .10, .29, timber);
  }
  const doorX = 3.68;
  box(doorX, 1.34, -4.35, 1.54, 2.64, .19, dark);
  const door = new THREE.Group();
  door.position.set(doorX - .66, .02, -4.21);
  scene.add(door);
  for (let i = 0; i < 6; i++) box(.11 + i * .219, 1.25, 0, .204, 2.48, .14, floorColors[i % 5], door);
  for (const y of [.52, 1.98]) box(.66, y, .09, 1.33, .12, .075, dark, door);
  cylinder(1.13, 1.13, .14, .068, .068, .055, gold, door).rotation.x = Math.PI / 2;
  const doorway = box(doorX, 1.25, -4.22, 1.27, 2.45, .04, dark);
  doorway.material = new THREE.MeshStandardMaterial({ color: 0x252b3b, emissive: 0x2b4261, emissiveIntensity: .7 });
  door.position.z = -4.14;

  function barrel(x, z, size = 1) {
    const group = new THREE.Group();
    group.position.set(x, 0, z);
    group.scale.setScalar(size);
    scene.add(group);
    cylinder(0, .23, 0, .42, .35, .45, timber, group);
    cylinder(0, .68, 0, .35, .42, .45, timber, group);
    for (const y of [.18, .72]) cylinder(0, y, 0, .412, .412, .09, 0x36333b, group);
    cylinder(0, .91, 0, .325, .325, .038, dark, group);
    block(x, z, .7 * size, .7 * size);
  }
  barrel(-4.36, 2.94, 1.15);
  barrel(-4.25, 3.82, .83);
  barrel(4.48, -2.9, .86);

  box(-4.56, .19, -1.39, 1.14, .37, 2.15, hearth);
  box(-4.89, 1.73, -1.39, .4, 3.44, 1.89, hearth);
  for (const z of [-2.14, -.64]) box(-4.45, .83, z, .78, 1.43, .48, hearth);
  box(-4.44, 1.64, -1.39, .94, .34, 2.01, 0x736265);
  box(-4.41, 1.86, -1.39, 1.16, .12, 2.17, timber);
  block(-4.51, -1.4, 1.15, 2.2);
  for (const z of [-1.61, -1.24]) box(-4.31, .41, z, .55, .12, .17, dark).rotation.y = z;
  const flames = [];
  for (let i = 0; i < 6; i++) {
    const flame = mesh(new THREE.ConeGeometry(.16, .58, 4), i % 2 ? 0xf67f1d : 0xffce58, -4.25 + (i % 2) * .15, .62, -1.69 + i * .12);
    flame.material = new THREE.MeshBasicMaterial({ color: i % 2 ? 0xff772f : 0xffce58 });
    flames.push(flame);
  }
  const fire = new THREE.PointLight(0xff8238, 14, 9, 1.75);
  fire.position.set(-3.8, 1.1, -1.39);
  scene.add(fire);

  box(-3.22, .055, -2.86, .82, .065, 1.35, 0x88623e);
  box(-3.22, .11, -3.32, .68, .09, .34, 0xdac3a2);
  box(-3.22, .098, -2.73, .79, .06, .88, 0x686348);

  function furniture(x, z, w, d, h) {
    box(x, h, z, w, .145, d, timber);
    for (const dx of [-1, 1]) for (const dz of [-1, 1]) {
      box(x + dx * (w / 2 - .16), h / 2, z + dz * (d / 2 - .13), .15, h, .15, wood);
    }
    block(x, z, w, d);
  }
  function mug(x, y, z) {
    cylinder(x, y + .12, z, .13, .115, .24, 0xb58353);
    cylinder(x, y + .245, z, .1, .1, .02, 0x503121);
    mesh(new THREE.TorusGeometry(.083, .023, 5, 8), gold, x + .132, y + .13, z);
  }
  function candle(x, y, z) {
    cylinder(x, y + .1, z, .07, .074, .2, 0xf1d8a2);
    const spark = mesh(new THREE.OctahedronGeometry(.06), gold, x, y + .257, z);
    spark.scale.y = 1.6;
    spark.material = new THREE.MeshBasicMaterial({ color: 0xffd685 });
    const light = new THREE.PointLight(0xffae55, 2.6, 4);
    light.position.set(x, y + .38, z);
    scene.add(light);
  }
  furniture(-1.65, 1.18, 2.4, 1.49, .82);
  furniture(-1.65, 2.38, 2.24, .45, .42);
  furniture(-1.65, -.02, 2.24, .45, .42);
  mug(-2.07, .9, .85);
  mug(-1.04, .9, 1.53);
  candle(-1.5, .9, 1.03);
  box(-1.62, .022, 1.17, 3.95, .018, 3.59, 0x81433e);
  for (const x of [-3.45, .21]) box(x, .036, 1.17, .077, .013, 3.37, 0xba7850);
  for (const z of [-.47, 2.81]) box(-1.62, .036, z, 3.7, .013, .077, 0xba7850);

  box(-.63, .48, -2.62, 2.68, .96, .73, wood);
  box(-.63, 1.01, -2.62, 2.86, .17, .95, timber);
  for (let i = 0; i < 7; i++) box(-1.77 + i * .38, .49, -2.245, .31, .74, .06, dark);
  block(-.63, -2.62, 2.86, .95);
  mug(-.82, 1.1, -2.65);
  candle(.36, 1.1, -2.55);
  for (const y of [1.09, 1.69]) {
    box(-1.99, y, -4.21, 2.25, .12, .45, timber);
    for (let i = 0; i < 5; i++) cylinder(-2.86 + i * .43, y + .23, -4.19, .12, .16, .31, [0x6b7971, 0x6e4643, 0xc69162][i % 3]);
  }

  function person(x, z, clothes, trim, skin, hair, apron) {
    const root = new THREE.Group();
    root.position.set(x, .024, z);
    scene.add(root);
    const body = new THREE.Group();
    root.add(body);
    for (const side of [-1, 1]) {
      box(side * .12, .20, .03, .17, .4, .18, dark, body);
      box(side * .12, .075, .075, .19, .14, .29, 0x2a2126, body);
      box(side * .32, .87, .01, .15, .46, .17, clothes, body).rotation.z = side * .15;
      box(side * .36, .63, .022, .13, .15, .15, skin, body);
    }
    cylinder(0, .56, 0, .25, .30, .33, clothes, body, 5).rotation.y = Math.PI / 5;
    cylinder(0, .94, 0, .32, .245, .46, clothes, body, 5).rotation.y = Math.PI / 5;
    box(0, .73, .20, .4, .09, .085, trim, body);
    if (apron) box(0, .58, .195, .34, .33, .08, 0xdeb080, body);
    cylinder(0, 1.20, 0, .10, .10, .17, skin, body);
    const head = mesh(new THREE.IcosahedronGeometry(.235, 1), skin, 0, 1.43, .015, body);
    head.scale.set(.86, 1.16, .92);
    if (apron) {
      const crown = mesh(new THREE.IcosahedronGeometry(.25, 1), hair, 0, 1.57, -.017, body);
      crown.scale.set(1.04, .76, .99);
      const back = mesh(new THREE.IcosahedronGeometry(.26, 1), hair, 0, 1.40, -.14, body);
      back.scale.set(.92, 1.24, .53);
      const fringe = mesh(new THREE.IcosahedronGeometry(.18, 0), 0x713d2e, -.050, 1.60, .139, body);
      fringe.scale.set(1.13, .42, .64);
      fringe.rotation.z = -.36;
      for (const side of [-1, 1]) {
        const lock = mesh(new THREE.IcosahedronGeometry(.19, 1), side > 0 ? 0x60342b : hair,
                          side * .186, 1.40, .067, body);
        lock.scale.set(.48, 1.13, .62);
        lock.rotation.z = side * -.20;
      }
    } else {
      const cap = mesh(new THREE.IcosahedronGeometry(.238, 0), hair, 0, 1.55, -.034, body);
      cap.scale.set(.97, .66, 1.04);
      box(0, 1.45, -.14, .30, .24, .13, hair, body);
    }
    for (const side of [-1, 1]) box(side * .072, 1.46, .203, .028, .034, .021, dark, body);
    box(0, 1.375, .213, .067, .022, .016, 0xa56959, body);
    return { root, body };
  }
  const marta = person(1.11, -2.43, 0x6c413f, gold, 0xdb9e78, 0x522b25, true);
  block(1.11, -2.43, .55, .50);
  const player = person(2.45, 3.37, 0x435f67, 0xbb955a, 0xce9877, 0x453132, false);
  player.root.rotation.y = Math.PI;
  const ring = new THREE.Mesh(new THREE.RingGeometry(.39, .44, 32), new THREE.MeshBasicMaterial({
    color: 0xf9cd8c, transparent: true, opacity: .75, side: THREE.DoubleSide,
  }));
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = .036;
  scene.add(ring);

  scene.add(new THREE.HemisphereLight(0xc2b0dc, 0x673927, 2.1));
  const key = new THREE.DirectionalLight(0xffd8a6, 3);
  key.position.set(4, 8, 3);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  Object.assign(key.shadow.camera, { left: -8, right: 8, top: 8, bottom: -8, far: 26 });
  key.shadow.normalBias = .035;
  scene.add(key);

  const target = new THREE.Vector3();
  const delta = new THREE.Vector3();
  const keys = new Set();
  const directions = { w: [0, -1], a: [-1, 0], s: [0, 1], d: [1, 0], arrowup: [0, -1], arrowleft: [-1, 0], arrowdown: [0, 1], arrowright: [1, 0] };
  const nearMarta = new THREE.Vector3(1.29, .024, -1.25);
  const nearRest = new THREE.Vector3(-3.22, .024, -2.86);
  let walking = false, stayAllowed = false, waypoints = [];
  const distance = () => player.root.position.distanceTo(nearMarta);
  function blocked(x, z) { return solids.some(s => Math.abs(x - s.x) < s.w && Math.abs(z - s.z) < s.d); }

  function go(point) {
    const start = player.root.position;
    const cell = ({x, z}) => [Math.round(x * 4), Math.round(z * 4)];
    const origin = cell(start);
    const destination = cell(point).join(",");
    const queue = [{ cell: origin, parent: null, direction: "" }];
    const visited = new Set([origin.join(",")]);
    for (let i = 0; i < queue.length; i++) {
      const entry = queue[i];
      const [x, z] = entry.cell;
      if (entry.cell.join(",") === destination) {
        waypoints = [point.clone()];
        let previousDirection = "";
        for (let step = entry; step.parent; step = step.parent) {
          if (step.direction !== previousDirection) {
            waypoints.unshift(new THREE.Vector3(step.cell[0] / 4, .024, step.cell[1] / 4));
          }
          previousDirection = step.direction;
        }
        target.copy(waypoints.shift());
        walking = true;
        return;
      }
      for (const [dx, dz] of Object.values(directions).slice(0, 4)) {
        const next = [x + dx, z + dz];
        const id = next.join(",");
        if (visited.has(id) || next[0] < -19 || next[0] > 19 || next[1] < -16 || next[1] > 16) continue;
        if (blocked(next[0] / 4, next[1] / 4)) continue;
        visited.add(id);
        queue.push({ cell: next, parent: entry, direction: `${dx},${dz}` });
      }
    }
    waypoints = [];
    target.copy(point);
    walking = true;
  }

  const resize = new ResizeObserver(() => {
    const { clientWidth: w, clientHeight: h } = stage;
    if (!w || !h) return;
    camera.aspect = w / h;
    const scale = Math.max(1, 1.16 / camera.aspect);
    camera.position.copy(focus).addScaledVector(new THREE.Vector3(10, 9.5, 13), scale);
    camera.lookAt(focus);
    camera.updateProjectionMatrix();
    renderer.setSize(w, h, false);
  });
  resize.observe(stage);
  const ray = new THREE.Raycaster();
  const ground = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
  renderer.domElement.addEventListener("pointerdown", event => {
    const bounds = renderer.domElement.getBoundingClientRect();
    ray.setFromCamera(new THREE.Vector2((event.clientX - bounds.left) / bounds.width * 2 - 1, 1 - (event.clientY - bounds.top) / bounds.height * 2), camera);
    const point = ray.ray.intersectPlane(ground, new THREE.Vector3());
    if (point && Math.abs(point.x) < 5 && Math.abs(point.z) < 4.4 && !blocked(point.x, point.z)) {
      point.y = .024;
      go(point);
    }
  });
  addEventListener("keydown", event => {
    const keyName = event.key.toLowerCase();
    if (!(keyName in directions) || event.altKey || event.ctrlKey || event.metaKey || event.target.closest("input, button, summary, a, textarea")) return;
    event.preventDefault();
    walking = false;
    waypoints = [];
    keys.add(keyName);
  });
  addEventListener("keyup", event => keys.delete(event.key.toLowerCase()));
  addEventListener("blur", () => keys.clear());

  function label(element, position) {
    const screen = position.project(camera);
    element.style.left = `${(screen.x + 1) * stage.clientWidth / 2}px`;
    element.style.top = `${(1 - screen.y) * stage.clientHeight / 2}px`;
  }
  let last = performance.now();
  renderer.setAnimationLoop(now => {
    const dt = Math.min((now - last) / 1000, .05);
    const time = now / 1000;
    last = now;
    delta.set(0, 0, 0);
    for (const keyName of keys) {
      const [x, z] = directions[keyName];
      delta.x += x;
      delta.z += z;
    }
    if (walking) delta.copy(target).sub(player.root.position);
    const move = delta.length();
    if (move > .045) {
      player.root.rotation.y = Math.atan2(delta.x, delta.z);
      delta.multiplyScalar(Math.min(dt * 3.65, move) / move);
      const pos = player.root.position;
      const x = THREE.MathUtils.clamp(pos.x + delta.x, -4.8, 4.87);
      const z = THREE.MathUtils.clamp(pos.z + delta.z, -4.02, 4.23);
      if (!blocked(x, pos.z)) pos.x = x;
      if (!blocked(pos.x, z)) pos.z = z;
    } else if (walking && waypoints.length) {
      target.copy(waypoints.shift());
    } else walking = false;
    marta.root.rotation.y = Math.atan2(player.root.position.x - marta.root.position.x, player.root.position.z - marta.root.position.z);
    marta.body.position.y = .014 * Math.sin(time * 2.8);
    player.body.position.y = move > .045 ? .038 * Math.abs(Math.sin(time * 13)) : 0;
    for (let i = 0; i < flames.length; i++) flames[i].scale.y = .75 + .29 * Math.sin(time * 6 + i * 2.5);
    fire.intensity = 13.5 + Math.sin(time * 7) + Math.sin(time * 11) * .65;
    const anchor = stayAllowed ? nearRest : nearMarta;
    ring.position.x = anchor.x;
    ring.position.z = anchor.z;
    label(maraMarker, new THREE.Vector3(1.11, 1.97, -2.43));
    label(restMarker, new THREE.Vector3(-3.22, .75, -2.86));
    onPosition(distance() < .77, stayAllowed && player.root.position.distanceTo(nearRest) < .54);
    renderer.render(scene, camera);
  });

  return {
    approach: () => go(nearMarta),
    shelter: () => go(nearRest),
    allowRest: (value) => { stayAllowed = value; restMarker.hidden = !value; },
    reset() {
      walking = false;
      waypoints = [];
      keys.clear();
      player.root.position.set(2.45, .024, 3.37);
      player.root.rotation.y = Math.PI;
    },
  };
}
