//#use sampling
//#use blend
uniform float u_pr, u_sig; uniform int u_rad, u_horiz, u_cut; uniform vec3 u_col;
void main() {
  vec4 c = texture(u_in, v_uv);
  ivec2 p = ivec2(gl_FragCoord.xy);
  int co = u_horiz == 1 ? p.y : p.x;
  int ln = u_horiz == 1 ? int(u_size.y) : int(u_size.x);
  float fln = float(ln);
  float acc = 0.0, ws = 0.0;
  for (int i = -u_rad; i <= u_rad; i++) {
    int idx = rfl101(co + i, ln);
    float d = min(float(idx), fln - 1.0 - float(idx)) / fln;
    float mk = d < u_pr * 0.5 ? 1.0 : 0.0;
    float wt = exp(-0.5 * float(i * i) / (u_sig * u_sig));
    acc += mk * wt;
    ws += wt;
  }
  float m = acc / ws;
  if (u_cut == 1) o = vec4(c.rgb, c.a * (1.0 - m));
  else o = blend_fx(c, u_col, m, 0, 1.0);
}
