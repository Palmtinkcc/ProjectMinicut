//#use blend
uniform vec3 u_col; uniform int u_mode; uniform float u_op;
void main() {
  vec4 c = texture(u_in, v_uv);
  o = blend_fx(c, u_col, 1.0, u_mode, u_op);
}
