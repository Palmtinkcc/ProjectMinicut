//#use sampling
uniform vec2 u_u; uniform float u_k;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float d = (xy.x - u_in_sz.x * 0.5) * (-u_u.y) + (xy.y - u_in_sz.y * 0.5) * u_u.x;
  o = bil_clear(xy - u_u * u_k * d);
}
