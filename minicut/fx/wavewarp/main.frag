//#use sampling
uniform vec2 u_a; uniform float u_k, u_t;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 s = vec2(xy.x + sin(xy.y * u_k + u_t) * u_a.x,
                xy.y + sin(xy.x * u_k * 0.9 - u_t) * u_a.y);
  o = bil(s);
}
