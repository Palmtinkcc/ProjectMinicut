//#use sampling
uniform float u_isc;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 c = u_in_sz * 0.5;
  o = bil(c + (xy - c) * u_isc);
}
