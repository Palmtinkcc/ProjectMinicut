//#use sampling
uniform float u_cx, u_cy, u_R, u_pow, u_shine, u_rim_w;

void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 d = xy - vec2(u_cx, u_cy);
  float r = length(d);
  bool ins = r < u_R;
  float t = clamp(r / u_R, 0.0, 1.0);
  float rs = ins ? (u_R * pow(t, u_pow) * 0.8) : r;
  vec2 s = ins ? (vec2(u_cx, u_cy) + (r > 1e-5 ? d * (rs / r) : vec2(0.0))) : xy;
  vec4 samp = bil(s);
  float rim = clamp(1.0 - abs(r - u_R) / u_rim_w, 0.0, 1.0);
  float spec_d = (d.x + u_R * 0.35) * (d.x + u_R * 0.35) + (d.y + u_R * 0.4) * (d.y + u_R * 0.4);
  float spec = exp(-spec_d / max(u_R * u_R * 0.0324, 1e-6)) * (ins ? 1.0 : 0.0) * u_shine;
  float shade = 1.0 - (t * t * t) * 0.35 * (ins ? 1.0 : 0.0);
  vec3 res = clamp(samp.rgb * shade + vec3((rim + spec) * 0.7), 0.0, 1.0);
  o = vec4(res, samp.a);
}
