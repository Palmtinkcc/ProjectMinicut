//#use sampling
uniform float u_a, u_s, u_t;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float dx = (sin(xy.y / u_s + u_t) + sin(xy.x / (u_s * 1.7) - u_t * 0.8) * 0.6) * u_a;
  float dy = (sin(xy.x / u_s + u_t * 1.2) + sin(xy.y / (u_s * 1.4) + u_t * 0.5) * 0.6) * u_a;
  o = bil(xy + vec2(dx, dy));
}
