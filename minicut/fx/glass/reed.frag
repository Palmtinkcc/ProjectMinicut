//#use sampling
uniform float u_s, u_st, u_sh, u_mina;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float ph = fmodp(xy.x / u_s, 1.0);
  float nrm = (ph - 0.5) * 2.0;
  float dx = nrm * u_st * 1.5;
  vec4 c = bil(vec2(xy.x + dx, xy.y));
  float sh = pow(clamp(nrm, 0.0, 1.0), 2.0) * u_sh;
  o = vec4(clamp(c.rgb + sh, 0.0, 1.0), max(c.a, u_mina));
}
