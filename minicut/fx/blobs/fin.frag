//#use blend
uniform sampler2D u_fld; uniform int u_mode; uniform float u_op;
void main() {
  vec4 base = texture(u_in, v_uv);
  vec4 fl = texture(u_fld, v_uv);
  float pa = smoothstep(0.7, 1.1, fl.a);
  o = blend_fx(base, fl.rgb, pa, u_mode, u_op);
}
