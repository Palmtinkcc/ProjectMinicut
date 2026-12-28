//#use sampling
uniform vec2 u_a; uniform float u_s, u_t, u_sh;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float wx = sin(xy.y / u_s + u_t) * u_a.x;
  float wy = sin(xy.x / u_s * 0.8 - u_t) * u_a.y;
  vec4 out_c = bil(xy + vec2(wx, wy));
  float sh = cos(xy.y / u_s + u_t) * u_sh;
  o = vec4(clamp(out_c.rgb * (1.0 + sh), 0.0, 1.0), out_c.a);
}
