//#use blend
uniform sampler2D u_lf; uniform vec2 u_c; uniform float u_s, u_str, u_amt; uniform vec3 u_col;
void main() {
  vec4 base = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  float streak = exp(-abs(xy.y - u_c.y) / (u_s * 0.02)) * exp(-abs(xy.x - u_c.x) / (u_s * 1.6)) * u_str;
  vec3 pat = (texture(u_lf, v_uv).rgb + streak * u_col) * u_amt;
  o = blend_fx(base, clamp(pat, 0.0, 2.0), 1.0, 3, 1.0);
}
