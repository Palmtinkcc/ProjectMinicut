//#use noise
//#use blend
uniform float u_s, u_t, u_con, u_op; uniform int u_pal, u_seed, u_mode;
vec3 _ramp3(float v, vec3 a, vec3 b, vec3 c) {
  return v < 0.5 ? mix(a, b, v * 2.0) : mix(b, c, (v - 0.5) * 2.0);
}
vec3 _palette(float f) {
  if (u_pal == 1) {
    return _ramp3(f, vec3(84, 1, 68)/255.0, vec3(141, 144, 33)/255.0, vec3(37, 231, 253)/255.0);
  }
  if (u_pal == 2) {
    return _ramp3(f, vec3(94, 4, 3)/255.0, vec3(216, 180, 0)/255.0, vec3(248, 240, 202)/255.0);
  }
  vec3 c0 = vec3(24, 0, 5)/255.0, c1 = vec3(160, 0, 75)/255.0, c2 = vec3(75, 0, 224)/255.0,
       c3 = vec3(0, 176, 255)/255.0, c4 = vec3(224, 255, 255)/255.0;
  if (f < 0.25) return mix(c0, c1, f * 4.0);
  if (f < 0.50) return mix(c1, c2, (f - 0.25) * 4.0);
  if (f < 0.75) return mix(c2, c3, (f - 0.50) * 4.0);
  return mix(c3, c4, (f - 0.75) * 4.0);
}
void main() {
  vec4 base = texture(u_in, v_uv);
  float f = n_fbm(floor(gl_FragCoord.xy), u_s, uint(u_seed), u_t, 4);
  f = clamp((f - 0.5) * u_con + 0.5, 0.0, 1.0);
  o = blend_fx(base, _palette(f), 1.0, u_mode, u_op);
}
