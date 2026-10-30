import * as THREE from 'three'
import type { WeatherSnapshot } from '../protocol/ecosystem'
import type { QualityPreset } from './SceneManager'

const PARTICLES: Record<QualityPreset, number> = { low: 400, medium: 1000, high: 2000 }

export function weatherParticleBudget(preset: QualityPreset): number {
  return PARTICLES[preset]
}

export function createWeatherEffects(
  scene: THREE.Scene,
  camera: THREE.Camera,
  preset: QualityPreset,
) {
  const capacity = PARTICLES[preset]
  const group = new THREE.Group()
  const positions = new Float32Array(capacity * 6)
  for (let index = 0; index < capacity; index++) {
    const x = pseudo(index * 3) * 60 - 30
    const y = pseudo(index * 3 + 1) * 30 - 10
    const z = pseudo(index * 3 + 2) * 60 - 30
    positions.set([x, y, z, x, y - 0.9, z], index * 6)
  }
  const rainGeometry = new THREE.BufferGeometry()
  rainGeometry.setAttribute('position', new THREE.BufferAttribute(positions, 3))
  rainGeometry.setDrawRange(0, 0)
  const rainMaterial = new THREE.LineBasicMaterial({
    color: 0xa8cce0,
    transparent: true,
    opacity: 0.52,
    depthWrite: false,
  })
  const rain = new THREE.LineSegments(rainGeometry, rainMaterial)
  group.add(rain)

  const cloudMaterial = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
    uniforms: { opacity: { value: 0.1 }, time: { value: 0 } },
    vertexShader: 'varying vec2 vUv; void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);}',
    fragmentShader: `varying vec2 vUv; uniform float opacity; uniform float time;
      float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
      void main(){vec2 p=vUv*12.0+vec2(time*0.01,0.0);float n=hash(floor(p));float radial=length(vUv-vec2(0.5));float edge=smoothstep(0.15,0.5,n)*(1.0-smoothstep(0.3,0.5,radial));gl_FragColor=vec4(vec3(0.72),opacity*edge);}`,
  })
  const cloud = new THREE.Mesh(new THREE.CircleGeometry(150, 64), cloudMaterial)
  cloud.rotation.x = Math.PI / 2
  cloud.position.y = 28
  group.add(cloud)

  const lightning = new THREE.PointLight(0xddeeff, 0, 150)
  lightning.position.set(0, 35, 0)
  group.add(lightning)
  scene.add(group)

  let particleCount = 0
  let animationOffset = 0
  let windSpeed = 0
  let windDirection = 0
  let lastLightningEvent = 0
  let connectionGeneration = -1

  return {
    group,
    camera,
    rain,
    cloud,
    lightning,
    get particleCount() { return particleCount },
    get animationOffset() { return animationOffset },
    apply(state: WeatherSnapshot, generation = 0) {
      if (generation !== connectionGeneration) {
        connectionGeneration = generation
        lastLightningEvent = 0
      }
      particleCount = Math.round(capacity * THREE.MathUtils.clamp(state.precipitationMmH / 12, 0, 1))
      rainGeometry.setDrawRange(0, particleCount * 2)
      rain.visible = particleCount > 0
      cloudMaterial.uniforms.opacity.value = state.cloudCover * 0.42
      cloud.visible = state.cloudCover > 0.001
      windSpeed = state.windSpeedMS
      windDirection = state.windDirectionRad
      if (state.lightningEventId > lastLightningEvent) {
        lastLightningEvent = state.lightningEventId
        lightning.intensity = 3 + state.stormIntensity * 5
      }
    },
    update(deltaSeconds: number, paused: boolean) {
      group.position.set(camera.position.x, camera.position.y + 5, camera.position.z)
      if (paused) return
      animationOffset += deltaSeconds
      rain.position.y = -((animationOffset * 18) % 30)
      cloudMaterial.uniforms.time.value = animationOffset * Math.max(0.2, windSpeed)
      cloud.rotation.z = windDirection
      lightning.intensity = Math.max(0, lightning.intensity - deltaSeconds * 12)
    },
    dispose() {
      scene.remove(group)
      rainGeometry.dispose()
      rainMaterial.dispose()
      cloud.geometry.dispose()
      cloudMaterial.dispose()
      group.clear()
    },
  }
}

function pseudo(index: number): number {
  const value = Math.sin(index * 12.9898 + 78.233) * 43758.5453
  return value - Math.floor(value)
}
