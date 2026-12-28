//#use sampling
uniform float u_base, u_s14, u_s20, u_rip, u_t;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float rip = sin(xy.x / u_s14 + u_t + xy.y / u_s20) * u_rip * (0.3 + (xy.y - u_base) / u_in_sz.y);
  o = bil(vec2(xy.x + rip, 2.0 * u_base - xy.y + rip * 0.5));
}
