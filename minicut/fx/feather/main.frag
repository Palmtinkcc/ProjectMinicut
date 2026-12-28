uniform float u_sz, u_curve; uniform int u_ell;
void main() {
  vec4 c = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  float m;
  if (u_ell == 1) {
    float r = length(vec2((xy.x / u_size.x - 0.5) * 2.0, (xy.y / u_size.y - 0.5) * 2.0));
    m = clamp((1.0 - r) / max(u_sz * 2.0, 1e-3), 0.0, 1.0);
  } else {
    float d = min(min(xy.x, u_size.x - 1.0 - xy.x) / u_size.x, min(xy.y, u_size.y - 1.0 - xy.y) / u_size.y) * 2.0;
    m = clamp(d / max(u_sz, 1e-3), 0.0, 1.0);
  }
  o = vec4(c.rgb, c.a * pow(m, u_curve));
}
