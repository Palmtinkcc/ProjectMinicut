//#use sampling
uniform float u_k;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float u = (xy.x - u_in_sz.x * 0.5) / (u_in_sz.x * 0.5);
  vec2 s = vec2(xy.x, xy.y + (u * u - 0.5) * u_k);
  o = bil_clear(s);
}
