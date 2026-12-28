//#use sampling
uniform float u_amt, u_t, u_bend; uniform int u_bot;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float yn = xy.y / u_in_sz.y;
  float f = u_bot == 1 ? (1.0 - yn) : yn;
  float sx = xy.x - sin(u_t + yn * u_bend) * pow(f, 1.5) * u_amt;
  o = bil(vec2(sx, xy.y));
}
