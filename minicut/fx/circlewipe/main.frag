uniform vec2 u_c; uniform float u_r, u_soft; uniform int u_hole;
void main() {
  vec4 c = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  float m = clamp((u_r - length(xy - u_c)) / u_soft + 0.5, 0.0, 1.0);
  o = vec4(c.rgb, c.a * (u_hole == 1 ? m : (1.0 - m)));
}
