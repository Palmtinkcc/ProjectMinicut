//#use sampling
uniform int u_n; uniform float u_L, u_amt, u_sh;
uniform float u_px[12], u_py[12], u_rad[12], u_dec[12];
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 disp = vec2(0.0);
  float shade = 0.0;
  for (int i = 0; i < u_n; i++) {
    vec2 dp = xy - vec2(u_px[i], u_py[i]);
    float d = length(dp);
    float dr = d - u_rad[i];
    float env = exp(-pow(dr / (u_L * 1.3), 2.0)) * u_dec[i] * sin(dr / u_L * 6.28318530718);
    disp += env * dp / max(d, 1.0) * u_amt;
    shade += env;
  }
  vec4 c = bil(xy + disp);
  o = vec4(clamp(c.rgb * (1.0 + shade * u_sh), 0.0, 1.0), c.a);
}
