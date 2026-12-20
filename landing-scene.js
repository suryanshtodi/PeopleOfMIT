import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {createMonsoonWeather} from './weather.js';

const host = document.querySelector('#world');
const button = document.querySelector('#motion');
const statusEl = document.querySelector('#scene-status');
const isMobile = matchMedia('(pointer: coarse)').matches || innerWidth < 760;

const renderer = new T.WebGLRenderer({antialias: !isMobile, alpha: false, powerPreference: 'high-performance'});
renderer.setPixelRatio(Math.min(devicePixelRatio, isMobile ? 1.0 : 1.35));
renderer.toneMapping = T.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;
host.append(renderer.domElement);

const scene = new T.Scene();
const hemi = new T.HemisphereLight(0x9fd0ea, 0x5a3e2e, 1.85);
const sun = new T.DirectionalLight(0xffcb88, 2.4);
scene.add(hemi, sun);
scene.background = new T.Color(0x1b3749);
scene.fog = new T.FogExp2(0x28495c, 0.0075);

const camera = new T.PerspectiveCamera(42, 1, 0.2, 150);
const model = (await new GLTFLoader().loadAsync('/plaza.glb')).scene;
scene.add(model);

// Dynamic monsoon weather (rain streaks, ground ripples, shelter overhangs).
const weather = createMonsoonWeather(scene, {
  maxDrops: isMobile ? 750 : 1500,
  maxRipples: isMobile ? 120 : 240,
  boxWidth: 64,
  boxHeight: 30,
  courtyardRadius: 19.3,
  floorY: 0.614,
  shelterOverhangs: true,
  initialTime: 42
});
weather.setQualityRatio(isMobile ? 0.55 : 0.88);
const rainMat = {opacity: 0.42};
const rain = {visible: true};
const positions = [];
const rainGeo = {attributes: {position: {needsUpdate: false}}};

const MOODS = {
  dusk: {
    label: 'Student Plaza at dusk',
    bg: 0x1b3749,
    fog: 0x28495c,
    fogDensity: 0.0075,
    hemiSky: 0x9fd0ea,
    hemiGround: 0x5a3e2e,
    hemiIntensity: 1.85,
    sunColor: 0xffcb88,
    sunIntensity: 2.4,
    sunPos: [-34, 32, 18],
    exposure: 1.08,
    rainOpacity: 0.42,
    rainSpeed: 7.5
  },
  monsoon: {
    label: 'Student Plaza in monsoon',
    bg: 0x182b37,
    fog: 0x243b49,
    fogDensity: 0.0145,
    hemiSky: 0x8fb5c9,
    hemiGround: 0x3b3d3a,
    hemiIntensity: 1.55,
    sunColor: 0xbed7e8,
    sunIntensity: 1.3,
    sunPos: [-12, 42, -16],
    exposure: 0.98,
    rainOpacity: 0.78,
    rainSpeed: 15.5
  },
  morning: {
    label: 'Student Plaza in the morning',
    bg: 0x6ba7c9,
    fog: 0xaad0df,
    fogDensity: 0.0045,
    hemiSky: 0xeaf7ff,
    hemiGround: 0x7d6546,
    hemiIntensity: 2.15,
    sunColor: 0xfff0cc,
    sunIntensity: 3.1,
    sunPos: [28, 38, 22],
    exposure: 1.12,
    rainOpacity: 0.0,
    rainSpeed: 0
  }
};

const VIEWS = {
  overview: {label: 'Overview', phase: 2.8, radius: 44, height: 22, target: [-3, 2.2, -3], orbit: 0.032},
  steps: {label: 'Circular steps', phase: 0.95, radius: 26, height: 10.5, target: [0, 1.8, 0], orbit: 0.018},
  canteen: {label: 'Chai & Noodles kiosk', phase: 4.15, radius: 23, height: 8.5, target: [-8, 2.4, -7], orbit: 0.012},
  archway: {label: 'Brick arches', phase: 2.15, radius: 29, height: 12.5, target: [4, 3.2, -5], orbit: 0.016}
};

const media = matchMedia('(prefers-reduced-motion: reduce)');
let paused = media.matches;
let activeMood = 'dusk';
let activeView = 'overview';

let phase = VIEWS.overview.phase;
let radius = VIEWS.overview.radius;
let height = VIEWS.overview.height;
const currentTarget = new T.Vector3(...VIEWS.overview.target);

let goalPhase = phase;
let goalRadius = radius;
let goalHeight = height;
const goalTarget = new T.Vector3(...VIEWS.overview.target);

let userInteracting = false;
let userIdleTimer = 0;
let dragX = 0;
let dragY = 0;
let last = 0;

// Smooth mood interpolation targets
const moodCurrent = {
  bg: new T.Color(MOODS.dusk.bg),
  fog: new T.Color(MOODS.dusk.fog),
  hemiSky: new T.Color(MOODS.dusk.hemiSky),
  hemiGround: new T.Color(MOODS.dusk.hemiGround),
  sunColor: new T.Color(MOODS.dusk.sunColor),
  sunPos: new T.Vector3(...MOODS.dusk.sunPos)
};

function updateStatus() {
  if (!statusEl) return;
  const mood = MOODS[activeMood];
  const view = VIEWS[activeView];
  statusEl.textContent = activeView === 'overview' ? mood.label : `${mood.label} · ${view.label}`;
}

function setMood(id) {
  if (!MOODS[id]) return;
  activeMood = id;
  updateStatus();
  if (paused) applyMood(1);
  window.dispatchEvent(new CustomEvent('plaza:mood', {detail: {id}}));
}

function setView(id) {
  if (!VIEWS[id]) return;
  activeView = id;
  const v = VIEWS[id];
  goalPhase = v.phase;
  goalRadius = v.radius;
  goalHeight = v.height;
  goalTarget.set(...v.target);
  userIdleTimer = 0;
  updateStatus();
  if (paused) {
    phase = goalPhase;
    radius = goalRadius;
    height = goalHeight;
    currentTarget.copy(goalTarget);
    render(0);
  }
  window.dispatchEvent(new CustomEvent('plaza:view', {detail: {id}}));
}

function applyMood(lerpAlpha) {
  const m = MOODS[activeMood];
  moodCurrent.bg.lerp(new T.Color(m.bg), lerpAlpha);
  moodCurrent.fog.lerp(new T.Color(m.fog), lerpAlpha);
  moodCurrent.hemiSky.lerp(new T.Color(m.hemiSky), lerpAlpha);
  moodCurrent.hemiGround.lerp(new T.Color(m.hemiGround), lerpAlpha);
  moodCurrent.sunColor.lerp(new T.Color(m.sunColor), lerpAlpha);
  moodCurrent.sunPos.lerp(new T.Vector3(...m.sunPos), lerpAlpha);

  scene.background.copy(moodCurrent.bg);
  scene.fog.color.copy(moodCurrent.fog);
  scene.fog.density = T.MathUtils.lerp(scene.fog.density, m.fogDensity, lerpAlpha);
  hemi.color.copy(moodCurrent.hemiSky);
  hemi.groundColor.copy(moodCurrent.hemiGround);
  hemi.intensity = T.MathUtils.lerp(hemi.intensity, m.hemiIntensity, lerpAlpha);
  sun.color.copy(moodCurrent.sunColor);
  sun.intensity = T.MathUtils.lerp(sun.intensity, m.sunIntensity, lerpAlpha);
  sun.position.copy(moodCurrent.sunPos);
  renderer.toneMappingExposure = T.MathUtils.lerp(renderer.toneMappingExposure, m.exposure, lerpAlpha);
  rainMat.opacity = T.MathUtils.lerp(rainMat.opacity, m.rainOpacity, lerpAlpha);
  rain.visible = rainMat.opacity > 0.02;
}

function resize() {
  const {width, height: h} = host.getBoundingClientRect();
  if (!width || !h) return;
  renderer.setSize(width, h, false);
  camera.aspect = width / h;
  camera.updateProjectionMatrix();
  render(0);
}

function render(dt) {
  const m = MOODS[activeMood];
  const v = VIEWS[activeView];

  if (!paused && dt > 0) {
    if (!userInteracting) {
      userIdleTimer += dt;
      if (userIdleTimer > 1.8) {
        goalPhase += dt * v.orbit;
      }
    }
    if (m.rainSpeed > 0) {
      for (let i = 1; i < positions.length; i += 3) {
        positions[i] -= dt * m.rainSpeed;
        if (positions[i] < 0) positions[i] = 40;
      }
      rainGeo.attributes.position.needsUpdate = true;
    }
  }

  const smooth = dt > 0 ? Math.min(1, dt * 4.2) : 1;
  phase = T.MathUtils.lerp(phase, goalPhase, smooth);
  radius = T.MathUtils.lerp(radius, goalRadius, smooth);
  height = T.MathUtils.lerp(height, goalHeight, smooth);
  currentTarget.lerp(goalTarget, smooth);

  applyMood(dt > 0 ? Math.min(1, dt * 3.0) : 1);

  const bob = paused ? 0 : Math.sin(phase * 0.7) * 1.1;
  camera.position.set(
    currentTarget.x + Math.cos(phase) * radius,
    Math.max(4.5, height + bob),
    currentTarget.z + Math.sin(phase) * radius
  );
  camera.lookAt(currentTarget);
  const wx = weather.update(dt, {anchorX: 0, anchorZ: 0, reducedMotion: media.matches, paused});
  weather.rainMat.uniforms.uOpacity.value = T.MathUtils.lerp(0.0, Math.min(0.65, rainMat.opacity + wx.rain * 0.25), activeMood === 'morning' ? 0 : 1);
  weather.rippleMat.uniforms.uOpacity.value = activeMood === 'morning' ? 0 : T.MathUtils.lerp(0.28, 0.52, wx.rain);
  renderer.render(scene, camera);
}

// Pointer drag-to-orbit directly on the hero canvas (works on mouse & touch).
function isInteractiveTarget(target) {
  return Boolean(target && target.closest('a,button,nav,.hero-body,.scene-tools,input,select'));
}

const cover = document.querySelector('.cover');
if (cover) {
  cover.style.cursor = 'grab';
  cover.addEventListener('pointerdown', (e) => {
    if (isInteractiveTarget(e.target)) return;
    userInteracting = true;
    userIdleTimer = 0;
    dragX = e.clientX;
    dragY = e.clientY;
    cover.style.cursor = 'grabbing';
    cover.setPointerCapture?.(e.pointerId);
  });
  cover.addEventListener('pointermove', (e) => {
    if (!userInteracting) return;
    const dx = e.clientX - dragX;
    const dy = e.clientY - dragY;
    dragX = e.clientX;
    dragY = e.clientY;
    goalPhase -= dx * 0.0065;
    goalHeight = T.MathUtils.clamp(goalHeight + dy * 0.075, 5.5, 38);
    if (paused) render(0);
  });
  const endDrag = () => {
    if (!userInteracting) return;
    userInteracting = false;
    cover.style.cursor = 'grab';
  };
  cover.addEventListener('pointerup', endDrag);
  cover.addEventListener('pointercancel', endDrag);
  cover.addEventListener('pointerleave', endDrag);
  cover.addEventListener('dblclick', (e) => {
    if (isInteractiveTarget(e.target)) return;
    setView(activeView);
  });
  cover.addEventListener('wheel', (e) => {
    if (e.ctrlKey || e.metaKey) return;
    if (window.scrollY > 120) return;
    if (isInteractiveTarget(e.target)) return;
    // Gentle zoom only when hovering over the open 3D area.
    goalRadius = T.MathUtils.clamp(goalRadius + e.deltaY * 0.018, 16, 62);
    userIdleTimer = 0;
  }, {passive: true});
}

function sync() {
  if (!button) return;
  button.textContent = paused ? 'Animate scenery' : 'Pause scenery';
  button.setAttribute('aria-pressed', String(paused));
}

if (button) {
  button.onclick = () => {
    paused = !paused;
    sync();
    if (!paused) last = performance.now();
  };
}
media.onchange = () => {
  paused = media.matches;
  sync();
};

window.plazaLanding = {
  setMood,
  setView,
  getState: () => ({mood: activeMood, view: activeView, paused})
};

applyMood(1);
updateStatus();
sync();
resize();
addEventListener('resize', resize);
renderer.setAnimationLoop((time) => {
  const dt = Math.min(0.05, Math.max(0, (time - last) / 1000));
  last = time;
  if (!document.hidden) render(paused ? 0 : dt);
});
document.addEventListener('visibilitychange', () => {
  last = performance.now();
});
