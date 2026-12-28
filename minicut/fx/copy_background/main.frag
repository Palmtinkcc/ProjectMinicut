uniform sampler2D u_bg; uniform float u_fill;
void main() {
  vec4 c = texture(u_in, v_uv);
  vec3 bg = texture(u_bg, v_uv).rgb;
  o = vec4(mix(bg, c.rgb, clamp(u_fill, 0.0, 1.0)), c.a);
}
