//#use sampling
uniform float u_sp, u_roll, u_thick, u_int;
void main() {
  vec4 c = texture(u_in, v_uv);
  float y = floor(gl_FragCoord.y);
  float ph = fmodp(y / u_sp + u_roll, 1.0);
  float dark = clamp(1.0 - abs(ph - 0.5) * 2.0 / u_thick, 0.0, 1.0);
  float m = 1.0 - (1.0 - dark) * u_int;
  o = vec4(clamp(c.rgb * m, 0.0, 1.0), c.a);
}
