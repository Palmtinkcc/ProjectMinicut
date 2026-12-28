//#use blend
uniform float u_sz, u_ft, u_rd, u_str; uniform int u_rect, u_mul; uniform vec2 u_c; uniform vec3 u_col;
void main() {
  vec4 c = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  float nx = (xy.x / u_size.x - 0.5 - u_c.x) * 2.0;
  float ny = (xy.y / u_size.y - 0.5 - u_c.y) * 2.0;
  float d;
  if (u_rect == 1) {
    d = max(abs(nx), abs(ny));
  } else {
    float asp = pow(u_size.x / u_size.y, -(1.0 - u_rd));
    d = length(vec2(nx * asp, ny));
  }
  float a = u_sz - u_ft * u_sz + 0.001;
  float b = u_sz + 0.5 * u_ft + 0.002;
  float m = smoothstep(a, b, d);
  o = blend_fx(c, u_col, m * u_str, u_mul == 1 ? 5 : 0, 1.0);
}
