//#use sampling
uniform vec2 u_c; uniform float u_k, u_ph, u_amt, u_ienv;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 d = xy - u_c;
  float r = length(d);
  float env = u_ienv > 0.0 ? exp(-r * u_ienv) : 1.0;
  float rs = max(0.0, r + sin(r * u_k - u_ph) * u_amt * env);
  vec2 s = r > 1e-6 ? (u_c + d * (rs / r)) : (u_c + vec2(rs, 0.0));
  o = bil(s);
}
