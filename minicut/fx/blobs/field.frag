uniform int u_n; uniform float u_bx[20], u_by[20], u_br2[20];
uniform vec3 u_c1, u_c2, u_c3;
void main() {
  vec2 xy = floor(gl_FragCoord.xy) * 2.0 + 0.5;
  float fld = 0.0;
  vec3 col = vec3(0.0);
  for (int i = 0; i < u_n; i++) {
    vec2 d = xy - vec2(u_bx[i], u_by[i]);
    float w = u_br2[i] / (dot(d, d) + 4.0);
    fld += w;
    vec3 ci = (i % 3 == 0) ? u_c1 : ((i % 3 == 1) ? u_c2 : u_c3);
    col += ci * w;
  }
  col /= max(fld, 1e-4);
  o = vec4(col, fld);
}
