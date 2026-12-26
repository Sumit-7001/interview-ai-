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

  vec3 col = white;
  col = mix(col, light, smoothstep(0.28, 0.52, shade));
  col = mix(col, dark, smoothstep(0.58, 0.88, shade));

  col = mix(col, vec3(.38,.96,1.), .65 * exp(-55. * pow(abs(uv.y - .49),2.)));
  col += .35 * (1. - smoothstep(.0,.009,abs(uv.y-.49)));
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

export default function FluidOrb({ level, playback, speaking }) {
  const orb = useRef(null)
  const waves = useRef(null)
  const talking = useRef(false)
  useEffect(() => { talking.current = speaking }, [speaking])

  useEffect(() => {
    const core = orb.current
    const ctx = waves.current.getContext('2d')
    const visual = shader(core)
    const reduced = matchMedia('(prefers-reduced-motion: reduce)')
    let raf, last = 0, volume = 0, time = 0

    function draw(now) {
      if (!reduced.matches) raf = requestAnimationFrame(draw)
      if (last && now - last < 32) return
      const dt = Math.min(.08, (now - last) / 1000)
      last = now
      const voice = talking.current ? (playback.current?.() ?? (.4 + .2 * Math.sin(now / 85) + .15 * Math.sin(now / 46))) : level.current
      volume += (voice - volume) * (voice > volume ? .52 : .19)
      time += dt * (.48 + 3 * volume)
      visual?.draw(time, volume)
      core.parentElement.style.transform = 'scale(' + (1 + volume * .19) + ')'
      ctx.clearRect(0, 0, 960, 400)
      ctx.strokeStyle = 'rgba(140,207,255,' + (.26 + volume * .36) + ')'
      ctx.lineWidth = 1.8
      for (let i = -10; i <= 10; i++) {
        ctx.beginPath()
        for (let x = 0; x <= 960; x += 4) {
          const u = x / 960
          const envelope = Math.sin(Math.PI * u)
          const wave = Math.sin(12 * u + .6 * Math.sin(time) + .25)
          const y = 200 + wave * (i * (11 + volume * 7) * envelope + 16 * Math.sin(time * 2 + 8 * u))
          ctx.lineTo(x, y)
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
