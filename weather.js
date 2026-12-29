import * as T from 'three';

const CYCLE_DURATION = 108;

// Keyframed Manipal monsoon cycle:
// 0s-14s dry break -> 14s-32s gathering clouds & drizzle -> 32s-62s steady shower
// -> 62s-88s gusty downpour -> 88s-108s clearing back into golden dry break.
const WEATHER_KEYS = [
  { t: 0,   rain: 0.00, overcast: 0.08, wind: 1.0, gust: 0.15 },
  { t: 14,  rain: 0.02, overcast: 0.14, wind: 1.3, gust: 0.20 },
  { t: 24,  rain: 0.26, overcast: 0.50, wind: 2.1, gust: 0.35 },
  { t: 36,  rain: 0.58, overcast: 0.78, wind: 3.1, gust: 0.50 },
  { t: 54,  rain: 0.72, overcast: 0.86, wind: 3.6, gust: 0.62 },
  { t: 66,  rain: 0.98, overcast: 1.00, wind: 5.2, gust: 1.00 },
  { t: 84,  rain: 0.92, overcast: 0.96, wind: 4.8, gust: 0.90 },
  { t: 96,  rain: 0.28, overcast: 0.48, wind: 2.0, gust: 0.35 },
  { t: 108, rain: 0.00, overcast: 0.08, wind: 1.0, gust: 0.15 },
];

function smoothstep(a, b, x) {
  const t = T.MathUtils.clamp((x - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
}

export function sampleWeatherState(weatherTime, reducedMotion = false) {
  const cycleTime = ((weatherTime % CYCLE_DURATION) + CYCLE_DURATION) % CYCLE_DURATION;
  let k0 = WEATHER_KEYS[0];
  let k1 = WEATHER_KEYS[1];
  for (let i = 0; i < WEATHER_KEYS.length - 1; i++) {
    if (cycleTime >= WEATHER_KEYS[i].t && cycleTime <= WEATHER_KEYS[i + 1].t) {
      k0 = WEATHER_KEYS[i];
      k1 = WEATHER_KEYS[i + 1];
      break;
    }
  }
  const f = smoothstep(k0.t, k1.t, cycleTime);
  const rain = T.MathUtils.lerp(k0.rain, k1.rain, f);
  const overcast = T.MathUtils.lerp(k0.overcast, k1.overcast, f);
  const baseWind = T.MathUtils.lerp(k0.wind, k1.wind, f);
  const gustAmp = T.MathUtils.lerp(k0.gust, k1.gust, f);

  // Rolling southwest Manipal monsoon gusts with slow directional drift.
  const gustWave = reducedMotion
    ? 0.25
    : 0.5 + 0.32 * Math.sin(weatherTime * 0.43) + 0.18 * Math.sin(weatherTime * 1.17 + 1.2);
  const windSpeed = baseWind + gustAmp * gustWave * (reducedMotion ? 0.6 : 2.6);
  const windAngle = -2.35 + (reducedMotion ? 0 : 0.26 * Math.sin(weatherTime * 0.19) + 0.12 * Math.cos(weatherTime * 0.51));
  const windX = Math.cos(windAngle) * windSpeed;
  const windZ = Math.sin(windAngle) * windSpeed;

  let label = 'Brief dry spell';
  if (rain >= 0.76) label = 'Gusty downpour';
  else if (rain >= 0.34) label = 'Monsoon shower';
  else if (rain >= 0.06) label = 'Light drizzle';

  return { rain, overcast, windX, windZ, windSpeed, label };
}

export function createSkyDome({ radius = 82 } = {}) {
  const geo = new T.SphereGeometry(radius, 28, 16);
  const mat = new T.ShaderMaterial({
    uniforms: {
      uTopColor: { value: new T.Color(0x4b7796) },
      uMidColor: { value: new T.Color(0x9dc7d0) },
      uHorColor: { value: new T.Color(0xf3d4a5) },
      uOvercast: { value: 0 },
      uTime: { value: 0 },
    },
    vertexShader: `
      varying vec3 vWorldPos;
      void main() {
        vWorldPos = position;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      uniform vec3 uTopColor;
      uniform vec3 uMidColor;
      uniform vec3 uHorColor;
      uniform float uOvercast;
      uniform float uTime;
      varying vec3 vWorldPos;

      float hash21(vec2 p) {
        p = fract(p * vec2(123.34, 456.21));
        p += dot(p, p + 45.32);
        return fract(p.x * p.y);
      }

      float vnoise(vec2 p) {
        vec2 i = floor(p);
        vec2 f = fract(p);
        vec2 u = f * f * (3.0 - 2.0 * f);
        return mix(
          mix(hash21(i), hash21(i + vec2(1.0, 0.0)), u.x),
          mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), u.x),
          u.y
        );
      }

      void main() {
        vec3 dir = normalize(vWorldPos);
        float h = clamp((dir.y + 0.08) / 0.88, 0.0, 1.0);
        vec3 col = h < 0.28
          ? mix(uHorColor, uMidColor, h / 0.28)
          : mix(uMidColor, uTopColor, (h - 0.28) / 0.72);

        // Subtle drifting monsoon cloud bands across upper sky when overcast rises.
        vec2 cloudUv = dir.xz / (abs(dir.y) + 0.24) * 1.15 + vec2(uTime * 0.015, uTime * 0.009);
        float clouds = vnoise(cloudUv) * 0.65 + vnoise(cloudUv * 2.3 - uTime * 0.01) * 0.35;
        float skyMask = smoothstep(0.06, 0.42, dir.y);
        vec3 cloudShade = mix(uTopColor * 0.85, uMidColor * 1.04, clouds);
        col = mix(col, cloudShade, uOvercast * 0.48 * skyMask);

        gl_FragColor = vec4(col, 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
    side: T.BackSide,
    depthWrite: false,
    fog: false,
  });
  const mesh = new T.Mesh(geo, mat);
  // Draw after opaque surfaces so hidden sky pixels skip the cloud shader.
  mesh.renderOrder = 10;
  mesh.frustumCulled = false;
  return mesh;
}

export function createMonsoonWeather(scene, {
  maxDrops = 1350,
  maxRipples = 220,
  boxWidth = 42,
  boxHeight = 22,
  courtyardRadius = 19.3,
  floorY = 0.614,
  shelterOverhangs = true,
  initialTime = 26,
} = {}) {
  const group = new T.Group();
  scene.add(group);

  // 1. Velocity-aligned GPU instanced rain streaks (single draw call).
  const baseQuad = new T.PlaneGeometry(1, 1);
  const rainGeo = new T.InstancedBufferGeometry();
  rainGeo.index = baseQuad.index;
  rainGeo.attributes.position = baseQuad.attributes.position;
  rainGeo.attributes.uv = baseQuad.attributes.uv;
  baseQuad.dispose();

  const dropSeeds = new Float32Array(maxDrops * 4);
  const dropLayers = new Float32Array(maxDrops * 3);
  for (let i = 0; i < maxDrops; i++) {
    dropSeeds[i * 4] = Math.random() - 0.5;
    dropSeeds[i * 4 + 1] = Math.random();
    dropSeeds[i * 4 + 2] = Math.random() - 0.5;
    dropSeeds[i * 4 + 3] = Math.random();

    const layer = i % 3;
    dropLayers[i * 3] = layer;
    dropLayers[i * 3 + 1] = 0.82 + Math.random() * 0.44 + layer * 0.08;
    dropLayers[i * 3 + 2] = Math.pow(Math.random(), 1.15);
  }
  rainGeo.setAttribute('aSeed', new T.InstancedBufferAttribute(dropSeeds, 4));
  rainGeo.setAttribute('aLayer', new T.InstancedBufferAttribute(dropLayers, 3));
  rainGeo.instanceCount = maxDrops;

  const rainMat = new T.ShaderMaterial({
    uniforms: {
      uTime: { value: initialTime },
      uIntensity: { value: 0 },
      uWind: { value: new T.Vector2(-1.5, -1.5) },
      uAnchor: { value: new T.Vector3(0, boxHeight * 0.5, 0) },
      uBoxSize: { value: new T.Vector3(boxWidth, boxHeight, boxWidth) },
      uColor: { value: new T.Color(0xcce4ee) },
      uOpacity: { value: 0.42 },
      uShelter: { value: shelterOverhangs ? 1 : 0 },
    },
    vertexShader: `
      attribute vec4 aSeed;
      attribute vec3 aLayer;

      uniform float uTime;
      uniform float uIntensity;
      uniform vec2 uWind;
      uniform vec3 uAnchor;
      uniform vec3 uBoxSize;
      uniform float uShelter;

      varying vec2 vUv;
      varying float vAlpha;

      void main() {
        vUv = uv;
        float threshold = aLayer.z;
        float dropVis = smoothstep(threshold, min(1.0, threshold + 0.14), uIntensity);
        if (dropVis <= 0.001) {
          vAlpha = 0.0;
          gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
          return;
        }

        float fallSpeed = (13.5 + 8.5 * uIntensity) * aLayer.y;
        float gustJitter = 0.86 + 0.28 * sin(uTime * 1.45 + aSeed.w * 6.28318);
        vec2 wind = uWind * gustJitter;
        vec3 vel = vec3(wind.x, -fallSpeed, wind.y);
        vec3 dir = normalize(vel);

        vec3 base = aSeed.xyz * uBoxSize;
        base.y -= uTime * fallSpeed;
        base.xz += wind * uTime;

        vec3 halfBox = uBoxSize * 0.5;
        vec3 rel = mod(base - uAnchor + halfBox, uBoxSize) - halfBox;
        vec3 worldPos = uAnchor + rel;

        // Keep rain from pouring straight through covered seating bays & shop arcade roofs.
        float shelterAlpha = 1.0;
        if (uShelter > 0.5 && worldPos.y < 5.3) {
          float radial = length(worldPos.xz);
          if (radial > 20.5 && radial < 28.0) {
            float deg = mod(degrees(atan(worldPos.z, worldPos.x)) + 360.0, 360.0);
            bool covered = (deg >= 7.0 && deg <= 119.0) || (deg >= 187.0 && deg <= 299.0);
            if (covered) {
              shelterAlpha = smoothstep(20.5, 20.1, radial);
            }
          }
        }

        vec3 toCam = normalize(cameraPosition - worldPos);
        vec3 side = cross(toCam, dir);
        float sideLen = length(side);
        side = sideLen > 0.001 ? side / sideLen : vec3(1.0, 0.0, 0.0);

        float streakLen = (0.55 + 0.72 * uIntensity) * (0.78 + 0.34 * aLayer.y);
        float streakWidth = (0.016 + 0.006 * aLayer.x) * (0.85 + 0.32 * uIntensity);

        // Quad position.x in [-0.5, 0.5], position.y in [-0.5, 0.5] -> stretch along -dir
        vec3 finalPos = worldPos + side * (position.x * streakWidth) - dir * ((position.y + 0.5) * streakLen);

        float distFade = 1.0 - smoothstep(uBoxSize.x * 0.34, uBoxSize.x * 0.5, length(rel.xz));
        float groundFade = smoothstep(0.35, 1.35, finalPos.y);
        float layerFade = mix(0.95, 0.58, aLayer.x * 0.5);
        vAlpha = dropVis * distFade * groundFade * shelterAlpha * layerFade;

        gl_Position = projectionMatrix * viewMatrix * vec4(finalPos, 1.0);
      }
    `,
    fragmentShader: `
      uniform vec3 uColor;
      uniform float uOpacity;
      varying vec2 vUv;
      varying float vAlpha;

      void main() {
        if (vAlpha <= 0.002) discard;
        float across = 1.0 - abs(vUv.x * 2.0 - 1.0);
        across = pow(max(across, 0.0), 1.5);
        // Brighter leading tip (vUv.y near 0) with soft tapered tail (vUv.y -> 1).
        float along = smoothstep(0.0, 0.14, vUv.y) * pow(max(1.0 - vUv.y, 0.0), 1.35);
        float alpha = across * along * vAlpha * uOpacity;
        if (alpha <= 0.002) discard;
        gl_FragColor = vec4(uColor, alpha);
      }
    `,
    transparent: true,
    depthWrite: false,
    side: T.DoubleSide,
  });

  const rainMesh = new T.Mesh(rainGeo, rainMat);
  rainMesh.frustumCulled = false;
  rainMesh.renderOrder = 3;
  group.add(rainMesh);

  // 2. Open-courtyard expanding puddle ripples (horizontal instanced quads, 1 draw call).
  const rippleBase = new T.PlaneGeometry(1, 1);
  rippleBase.rotateX(-Math.PI / 2);
  const rippleGeo = new T.InstancedBufferGeometry();
  rippleGeo.index = rippleBase.index;
  rippleGeo.attributes.position = rippleBase.attributes.position;
  rippleGeo.attributes.uv = rippleBase.attributes.uv;
  rippleBase.dispose();

  const ripplePos = new Float32Array(maxRipples * 3);
  const rippleSeed = new Float32Array(maxRipples * 4);
  for (let i = 0; i < maxRipples; i++) {
    const theta = Math.random() * Math.PI * 2;
    const rad = Math.sqrt(Math.random()) * courtyardRadius;
    ripplePos[i * 3] = Math.cos(theta) * rad;
    ripplePos[i * 3 + 1] = floorY;
    ripplePos[i * 3 + 2] = Math.sin(theta) * rad;

    rippleSeed[i * 4] = Math.random();
    rippleSeed[i * 4 + 1] = 0.85 + Math.random() * 0.75;
    rippleSeed[i * 4 + 2] = 0.78 + Math.random() * 0.55;
    rippleSeed[i * 4 + 3] = Math.pow(Math.random(), 1.1);
  }
  rippleGeo.setAttribute('aPos', new T.InstancedBufferAttribute(ripplePos, 3));
  rippleGeo.setAttribute('aSeed', new T.InstancedBufferAttribute(rippleSeed, 4));
  rippleGeo.instanceCount = maxRipples;

  const rippleMat = new T.ShaderMaterial({
    uniforms: {
      uTime: { value: initialTime },
      uIntensity: { value: 0 },
      uColor: { value: new T.Color(0xdcf0f7) },
      uOpacity: { value: 0.44 },
    },
    vertexShader: `
      attribute vec3 aPos;
      attribute vec4 aSeed;
      uniform float uTime;
      uniform float uIntensity;
      varying vec2 vUv;
      varying float vLife;
      varying float vAlpha;

      void main() {
        vUv = uv;
        float thresh = aSeed.w;
        float rippleVis = smoothstep(thresh, min(1.0, thresh + 0.16), uIntensity);
        if (rippleVis <= 0.001) {
          vAlpha = 0.0;
          gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
          return;
        }
        float life = fract(uTime * aSeed.y + aSeed.x);
        vLife = life;
        float scale = (0.14 + 0.54 * life) * aSeed.z;
        vec3 worldPos = aPos + vec3(position.x * scale, 0.0, position.z * scale);
        vAlpha = rippleVis * smoothstep(0.0, 0.08, life) * pow(1.0 - life, 1.25);
        gl_Position = projectionMatrix * viewMatrix * vec4(worldPos, 1.0);
      }
    `,
    fragmentShader: `
      uniform vec3 uColor;
      uniform float uOpacity;
      varying vec2 vUv;
      varying float vLife;
      varying float vAlpha;

      void main() {
        if (vAlpha <= 0.002) discard;
        float d = length(vUv - 0.5) * 2.0;
        float outerRing = smoothstep(0.72, 0.86, d) * (1.0 - smoothstep(0.86, 1.0, d));
        float innerRing = smoothstep(0.36, 0.48, d) * (1.0 - smoothstep(0.48, 0.60, d)) * (1.0 - vLife * 0.7);
        float alpha = (outerRing + innerRing * 0.55) * vAlpha * uOpacity;
        if (alpha <= 0.002) discard;
        gl_FragColor = vec4(uColor, alpha);
      }
    `,
    transparent: true,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -1,
    polygonOffsetUnits: -1,
  });

  const rippleMesh = new T.Mesh(rippleGeo, rippleMat);
  rippleMesh.frustumCulled = false;
  rippleMesh.renderOrder = 2;
  group.add(rippleMesh);

  // 3. Micro impact splash crowns (billboarded vertical droplet bursts on rain impact, 1 draw call).
  const splashQuad = new T.PlaneGeometry(1, 1);
  const splashGeo = new T.InstancedBufferGeometry();
  splashGeo.index = splashQuad.index;
  splashGeo.attributes.position = splashQuad.attributes.position;
  splashGeo.attributes.uv = splashQuad.attributes.uv;
  splashQuad.dispose();

  splashGeo.setAttribute('aPos', rippleGeo.attributes.aPos);
  splashGeo.setAttribute('aSeed', rippleGeo.attributes.aSeed);
  splashGeo.instanceCount = maxRipples;

  const splashMat = new T.ShaderMaterial({
    uniforms: {
      uTime: { value: initialTime },
      uIntensity: { value: 0 },
      uColor: { value: new T.Color(0xe5f4fa) },
      uOpacity: { value: 0.42 },
    },
    vertexShader: `
      attribute vec3 aPos;
      attribute vec4 aSeed;
      uniform float uTime;
      uniform float uIntensity;
      varying vec2 vUv;
      varying float vAlpha;

      void main() {
        vUv = uv;
        float thresh = aSeed.w;
        float splashVis = smoothstep(thresh, min(1.0, thresh + 0.16), uIntensity);
        float life = fract(uTime * aSeed.y + aSeed.x);
        if (splashVis <= 0.001 || life > 0.28) {
          vAlpha = 0.0;
          gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
          return;
        }
        float p = life / 0.28;
        float arc = sin(p * 3.14159265);
        float width = (0.06 + 0.13 * p) * aSeed.z;
        float height = (0.04 + 0.14 * arc) * aSeed.z;

        vec2 flatCam = vec2(cameraPosition.x - aPos.x, cameraPosition.z - aPos.z);
        float flatLen = length(flatCam);
        vec2 camDir = flatLen > 0.001 ? flatCam / flatLen : vec2(0.0, 1.0);
        vec3 right = vec3(-camDir.y, 0.0, camDir.x);
        vec3 worldPos = aPos + right * (position.x * width) + vec3(0.0, (position.y + 0.5) * height, 0.0);
        vAlpha = splashVis * arc * (1.0 - p * 0.4);
        gl_Position = projectionMatrix * viewMatrix * vec4(worldPos, 1.0);
      }
    `,
    fragmentShader: `
      uniform vec3 uColor;
      uniform float uOpacity;
      varying vec2 vUv;
      varying float vAlpha;

      void main() {
        if (vAlpha <= 0.002) discard;
        // Three tiny splash droplets bursting from impact center.
        float d1 = length(vUv - vec2(0.24, 0.62));
        float d2 = length(vUv - vec2(0.50, 0.80));
        float d3 = length(vUv - vec2(0.76, 0.60));
        float crown = smoothstep(0.14, 0.03, d1) + smoothstep(0.15, 0.03, d2) + smoothstep(0.14, 0.03, d3);
        float baseMist = smoothstep(0.5, 0.05, length(vec2(vUv.x - 0.5, vUv.y * 1.4))) * 0.45;
        float alpha = clamp(crown + baseMist, 0.0, 1.0) * vAlpha * uOpacity;
        if (alpha <= 0.002) discard;
        gl_FragColor = vec4(uColor, alpha);
      }
    `,
    transparent: true,
    depthWrite: false,
    side: T.DoubleSide,
  });

  const splashMesh = new T.Mesh(splashGeo, splashMat);
  splashMesh.frustumCulled = false;
  splashMesh.renderOrder = 3;
  group.add(splashMesh);

  let weatherTime = initialTime;

  function setQualityRatio(ratio) {
    const r = T.MathUtils.clamp(ratio, 0.2, 1);
    rainGeo.instanceCount = Math.max(120, Math.round(maxDrops * r));
    const rippleCount = Math.max(40, Math.round(maxRipples * r));
    rippleGeo.instanceCount = rippleCount;
    splashGeo.instanceCount = rippleCount;
  }

  function update(dt, {
    anchorX = 0,
    anchorY = 0,
    anchorZ = 0,
    reducedMotion = false,
    preview = null,
    paused = false,
  } = {}) {
    if (!paused) {
      weatherTime += dt * (reducedMotion ? 0.55 : 1.0);
    }
    const state = sampleWeatherState(preview ?? weatherTime, reducedMotion);
    const hasRain = state.rain > 0.01;
    rainMesh.visible = hasRain;
    rippleMesh.visible = hasRain;
    splashMesh.visible = hasRain && !reducedMotion;

    rainMat.uniforms.uTime.value = weatherTime;
    rainMat.uniforms.uIntensity.value = state.rain;
    rainMat.uniforms.uWind.value.set(state.windX, state.windZ);
    rainMat.uniforms.uAnchor.value.set(anchorX, anchorY + boxHeight * 0.46, anchorZ);

    rippleMat.uniforms.uTime.value = weatherTime;
    rippleMat.uniforms.uIntensity.value = state.rain;

    splashMat.uniforms.uTime.value = weatherTime;
    splashMat.uniforms.uIntensity.value = state.rain;

    return state;
  }

  function dispose() {
    rainGeo.dispose();
    rainMat.dispose();
    rippleGeo.dispose();
    rippleMat.dispose();
    splashGeo.dispose();
    splashMat.dispose();
    scene.remove(group);
  }

  return { group, rainMat, rippleMat, splashMat, setQualityRatio, update, dispose };
}
