//#use noise
//#use blend
uniform vec2 u_o; uniform float u_far, u_s, u_t, u_band, u_pr, u_k; uniform int u_sp, u_seed;
vec3 _glow_col(float v) {
  vec3 c0 = vec3(0.0);
  vec3 c1 = vec3(0.0, 45.0, 179.0) / 255.0;
  vec3 c2 = vec3(90.0, 207.0, 255.0) / 255.0;
  return v < 0.5 ? mix(c0, c1, v * 2.0) : mix(c1, c2, (v - 0.5) * 2.0);
}
void main() {
  vec4 c = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  uint sd = uint(u_seed);
  float d = length(xy - u_o) / u_far;
  float n = n_fbm(xy, u_s, sd, 0.0, 5);
  float f = d * 0.7 + (1.0 - n) * 0.3;
  bool burnt = f < u_t;
  float ch = clamp(1.0 - (f - u_t) / u_band, 0.0, 1.0) * (burnt ? 0.0 : 1.0);
  float gl = clamp(1.0 - abs(f - u_t) / (u_band * 0.35), 0.0, 1.0);
  vec3 f3 = c.rgb * (1.0 - ch * 0.9) + _glow_col(gl) * gl * 1.2;
  vec4 out_c = vec4(clamp(f3, 0.0, 1.0), c.a * (burnt ? 0.0 : 1.0));
  float sp = 0.0;
  float sr = max(1.0, 1.2 * u_k) + 1.5 * u_k;
  for (int i = 0; i < u_sp; i++) {
    vec2 sp_p = vec2(n_rnd(ivec2(i, 10), sd + 5u) * u_size.x, n_rnd(ivec2(i, 11), sd + 5u) * u_size.y);
    float sd_f = length(sp_p - u_o) / u_far * 0.7 + (1.0 - n_fbm(sp_p, u_s, sd, 0.0, 5)) * 0.3;
    if (abs(sd_f - u_t) < 0.15) {
      vec2 q = vec2(sp_p.x, sp_p.y - u_pr * 40.0 * u_k);
      float dist = length(xy - q);
      sp = max(sp, exp(-0.5 * dist * dist / max(1.0, sr * sr * 0.35)) * 1.1);
    }
  }
  o = blend_fx(out_c, vec3(71.0, 179.0, 255.0) / 255.0, clamp(sp, 0.0, 1.0), 3, 1.0);
}
