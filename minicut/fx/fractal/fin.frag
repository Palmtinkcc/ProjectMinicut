//#use blend
uniform sampler2D u_fr; uniform int u_mode; uniform float u_op;
void main() {
  vec4 base = texture(u_in, v_uv);
  vec3 pat = texture(u_fr, v_uv).rgb;
  o = blend_fx(base, pat, 1.0, u_mode, u_op);
}
