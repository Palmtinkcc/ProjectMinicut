//#use blend
uniform sampler2D u_bl;
void main() {
  vec4 c = texture(u_in, v_uv);
  vec3 bl = texture(u_bl, v_uv).rgb;
  o = blend_fx(c, bl, 1.0, 2, 0.7);
}
