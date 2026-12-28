//#use sampling
uniform float u_hz, u_rip, u_L, u_dep, u_rf, u_t; uniform vec3 u_col;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  if (xy.y <= u_hz) {
    o = texelFetch(u_in, ivec2(xy), 0);
    return;
  }
  float d = max(xy.y - u_hz, 0.0) / max(1.0, u_in_sz.y - u_hz);
  float wave = (sin(xy.x / (u_L * (0.4 + d * 0.9)) + u_t + d * 6.0)
              + 0.5 * sin(xy.x / (u_L * 0.6 * (0.4 + d)) - u_t * 1.3)) * u_rip * (0.2 + d);
  vec2 s = vec2(xy.x + wave, u_hz - (xy.y - u_hz) * u_dep + wave * 0.6);
  vec4 refl = bil(s);
  vec3 res = refl.rgb * u_rf * (1.0 - d * 0.3) + u_col * (1.0 - u_rf) * 0.5 + u_col * (0.25 * d);
  float sp = pow(clamp(sin(xy.x / 40.0 + u_t * 2.0 + d * 10.0) * sin(d * 30.0 - u_t), 0.0, 1.0), 8.0) * 0.3 * d;
  o = vec4(clamp(res + sp, 0.0, 1.0), refl.a);
}
