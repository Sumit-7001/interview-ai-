import { useRef, useEffect } from 'react'

const VERT = `
attribute vec2 a_pos;
void main() {
  gl_Position = vec4(a_pos, 0.0, 1.0);
}
`

const FRAG = `
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif

uniform vec2 u_resolution;
uniform float u_time;
uniform float u_level;

float hash(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

float noise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(
    mix(hash(i + vec2(0.0, 0.0)), hash(i + vec2(1.0, 0.0)), u.x),
    mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x),
    u.y
  );
}

float fbm(vec2 p) {
  float v = 0.0;
  float a = 0.6;
  for (int i = 0; i < 3; i++) {
    v += a * noise(p);
    p *= 2.0;
    a *= 0.5;
  }
  return v;
}

void main() {
  vec2 uv = gl_FragCoord.xy / u_resolution.xy;
  float t = u_time * 0.22;

  vec2 drift = vec2(
    sin(t) + 0.6 * sin(t * 1.7 + 1.3),
    cos(t * 0.8) + 0.6 * cos(t * 1.3 + 2.1)
  );

  vec2 p = vec2(uv.x * 1.8, uv.y * 1.0) + drift * 0.7;

  vec2 q = vec2(fbm(p + drift), fbm(p + vec2(3.2, 1.5) - drift));
  float f = fbm(p + 1.2 * q);

  float wave = sin(uv.x * 6.0 + t * 2.0) * (0.12 + u_level * 0.1);
  uv.y += wave + (f - 0.5) * 0.28;
  vec3 u_color = mix(vec3(0.01,0.50,1.),vec3(.29,.16,1.),uv.x);
  float g = clamp(1.0 - uv.y, 0.0, 1.0);
  float anchor = smoothstep(0.0, 0.3, uv.y);
  float shade = clamp(g + (f - 0.5) * 0.8 * anchor, 0.0, 1.0);

  vec3 white = vec3(0.99, 1.0, 1.0);
  vec3 light = mix(white, u_color, 0.5);
  vec3 dark = u_color;

  vec3 col = mix(vec3(.35,.95,1.),white,smoothstep(.64,.95,uv.y));
  col = mix(col, light, smoothstep(0.28, 0.52, shade));
  col = mix(col, dark, smoothstep(0.58, 0.88, shade));

  col = mix(col, vec3(.38,.96,1.), .65 * exp(-55. * pow(abs(uv.y - .49),2.)));
  col += .35 * (1. - smoothstep(.0,.009,abs(uv.y-.49)));
  vec2 pos = gl_FragCoord.xy / u_resolution.xy - .5;
  float rim = smoothstep(.32,.5,length(pos));
  col = mix(col, mix(vec3(.64,.38,1.),vec3(.32,.92,1.),.5+pos.y),rim*.64);
  col += .29*exp(-58.*dot(pos-vec2(-.16,.26),pos-vec2(-.16,.26)));
  float edge = 1. - smoothstep(.49,.5,distance(gl_FragCoord.xy / u_resolution.xy,vec2(.5)));

  gl_FragColor = vec4(col * edge, edge);
}
`

function compile(gl, type, src) {
  const shader = gl.createShader(type)
  if (!shader) return null
  gl.shaderSource(shader, src)
  gl.compileShader(shader)
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    console.error(gl.getShaderInfoLog(shader))
    gl.deleteShader(shader)
    return null
  }
  return shader
}

function shader(canvas) {
    const gl = canvas.getContext('webgl', { antialias: true, alpha: true })
    if (!gl) return

    const program = gl.createProgram()
    const vert = compile(gl, gl.VERTEX_SHADER, VERT)
    const frag = compile(gl, gl.FRAGMENT_SHADER, FRAG)
    if (!program || !vert || !frag) return

    gl.attachShader(program, vert)
    gl.attachShader(program, frag)
    gl.linkProgram(program)
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
      console.error(gl.getProgramInfoLog(program))
      return
    }
    gl.useProgram(program)

    const buffer = gl.createBuffer()
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer)
    gl.bufferData(
      gl.ARRAY_BUFFER,
      new Float32Array([-1, -1, 1, -1, -1, 1, -1, 1, 1, -1, 1, 1]),
      gl.STATIC_DRAW,
    )
    const aPos = gl.getAttribLocation(program, 'a_pos')
    gl.enableVertexAttribArray(aPos)
    gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0)

    const uResolution = gl.getUniformLocation(program, 'u_resolution')
    const uTime = gl.getUniformLocation(program, 'u_time')
    const intensity = gl.getUniformLocation(program, 'u_level')
    gl.viewport(0, 0, canvas.width, canvas.height)
    gl.uniform2f(uResolution, canvas.width, canvas.height)
    return {
      draw(time, level) {
        gl.uniform1f(uTime, time)
        gl.uniform1f(intensity, level)
        gl.drawArrays(gl.TRIANGLES, 0, 6)
      },
      dispose() {
        gl.deleteProgram(program)
        gl.deleteShader(vert)
        gl.deleteShader(frag)
        gl.deleteBuffer(buffer)
      }
    }
}

export default function FluidOrb({ level, playback, speaking, thinking }) {
  const orb = useRef(null)
  const waves = useRef(null)
  const processing = useRef(false)
  useEffect(() => { processing.current = thinking }, [thinking])
  const talking = useRef(false)
  useEffect(() => { talking.current = speaking }, [speaking])

  useEffect(() => {
    const core = orb.current
    const ctx = waves.current.getContext('2d')
    const visual = shader(core)
    const reduced = matchMedia('(prefers-reduced-motion: reduce)')
    const history = new Float32Array(42)
    let raf, last = 0, volume = 0, time = 0

    function draw(now) {
      if (!reduced.matches) raf = requestAnimationFrame(draw)
      if (last && now - last < 32) return
      const dt = Math.min(.08, (now - last) / 1000)
      last = now
      const voice = talking.current ? playback.current?.() : level.current
      volume += ((voice || 0) - volume) * (voice > volume ? .52 : .19)
      time += dt * ((processing.current ? 2 : talking.current ? 1 : .48) + 3 * volume)
      visual?.draw(time, volume)
      core.parentElement.style.transform = 'scale(' + (1 + .014 * Math.sin(time * 2) + volume * .14) + ')'
      ctx.clearRect(0, 0, 960, 400)
      // Mirror measured amplitude history outwards from the orb.
      history.copyWithin(1, 0, history.length - 1)
      history[0] = voice || 0
      ctx.lineCap = 'round'
      ctx.lineWidth = 5
      ctx.strokeStyle = 'rgba(103,207,255,.76)'
      for (let i = 0; i < history.length; i++) {
        if (history[i] <= .004) continue
        const fade = 1 - i / history.length
        const height = history[i] * 120 * fade
        ctx.globalAlpha = fade
        ctx.beginPath()
        for (const side of [-1, 1]) {
          const x = 480 + side * (140 + i * 8)
          ctx.moveTo(x, 200 - height)
          ctx.lineTo(x, 200 + height)
        }
        ctx.stroke()
      }
    }
    draw(performance.now())
    return () => {
      cancelAnimationFrame(raf)
      visual?.dispose()
    }
  }, [level, playback])

  return <div className="fluid-voice" aria-hidden="true">
    <canvas ref={waves} width="960" height="400"/>
    <div className="fluid-core"><canvas ref={orb} width="320" height="320"/></div>
  </div>
}
