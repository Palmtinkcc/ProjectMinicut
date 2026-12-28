//#use sampling
uniform float u_s, u_ca, u_sa, u_dot, u_aa; uniform int u_cd, u_inv; uniform vec3 u_ink, u_paper;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float a0 = texelFetch(u_in, ivec2(xy), 0).a;
  float u = xy.x * u_ca + xy.y * u_sa;
  float v = -xy.x * u_sa + xy.y * u_ca;
  float iu = floor(u / u_s) + 0.5;
  float iv = floor(v / u_s) + 0.5;
  float cx = (iu * u_s) * u_ca - (iv * u_s) * u_sa;
  float cy = (iu * u_s) * u_sa + (iv * u_s) * u_ca;
  vec3 samp = bil_rep(clamp(vec2(cx, cy), vec2(0.0), u_in_sz - 1.0)).rgb;
  float L = lum(samp);
  float val = u_inv == 1 ? L : (1.0 - L);
  float r = sqrt(clamp(val, 0.0, 1.0)) * u_s * 0.72 * u_dot;
  float d = length(vec2(u - iu * u_s, v - iv * u_s));
  float m = clamp((r - d) / u_aa + 0.5, 0.0, 1.0);
  vec3 ink = u_cd == 1 ? samp : u_ink;
  o = vec4(mix(u_paper, ink, m), a0);
}
