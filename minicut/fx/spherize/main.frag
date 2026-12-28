//#use sampling
uniform float u_a;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 c = u_in_sz * 0.5;
  vec2 n = (xy - c) / c;
  float r2 = dot(n, n);
  float f = r2 < 1.0 ? 1.0 - (1.0 - sqrt(r2)) * u_a : 1.0;
  vec2 s = clamp(c + n * f * c, vec2(0.0), u_in_sz - 1.0);
  o = bil_rep(s);
}
