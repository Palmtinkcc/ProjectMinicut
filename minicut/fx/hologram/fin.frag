uniform sampler2D u_edges; uniform vec3 u_col; uniform float u_sp, u_roll, u_glow, u_op;
void main() {
  vec4 c = texture(u_in, v_uv);
  float y = floor(gl_FragCoord.xy).y;
  float g = lum(c.rgb);
  vec3 holo = c.rgb * 0.35 + u_col * (g * 1.1 + 0.12);
  float sl = 0.65 + 0.35 * sin((y / u_sp + u_roll) * 6.28318530718);
  vec3 e = texture(u_edges, v_uv).r * u_col * (1.5 * u_glow);
  float a = c.a * u_op * (0.7 + 0.3 * sl);
  o = vec4(clamp(holo * sl + e, 0.0, 1.0), a);
}
