uniform sampler2D u_acc; uniform float u_amt;
void main() {
  vec4 c = texture(u_in, v_uv);
  vec3 acc = texture(u_acc, v_uv).rgb;
  o = vec4(clamp(mix(c.rgb, max(c.rgb, acc), u_amt), 0.0, 1.0), c.a);
}
