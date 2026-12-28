uniform int u_julia, u_it; uniform float u_zoom, u_sh; uniform vec2 u_jc; uniform vec3 u_c1, u_c2, u_c3;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float x = (xy.x / max(1.0, u_size.x - 1.0) * 2.0 - 1.0) * (u_size.x / u_size.y);
  float y = (xy.y / max(1.0, u_size.y - 1.0) * 2.0 - 1.0);
  vec2 p = vec2(x, y) * u_zoom;
  vec2 z = u_julia == 1 ? p : vec2(0.0);
  vec2 cc = u_julia == 1 ? u_jc : (p - vec2(0.5, 0.0));
  bool alive = true;
  float n = 0.0;
  for (int i = 0; i < u_it; i++) {
    z = vec2(z.x * z.x - z.y * z.y, 2.0 * z.x * z.y) + cc;
    float mag = length(z);
    if (mag > 4.0) {
      n = float(i + 1) - log2(log(mag + 1e-9) + 1e-9);
      alive = false;
      break;
    }
  }
  if (alive) {
    o = vec4(u_c1 * 0.4, 1.0);
  } else {
    float v = 0.5 + 0.5 * sin(n * 0.25 + u_sh);
    vec3 col = v < 0.5 ? mix(u_c1, u_c2, v * 2.0) : mix(u_c2, u_c3, (v - 0.5) * 2.0);
    o = vec4(col, 1.0);
  }
}
