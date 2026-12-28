//#use sampling
uniform float u_R, u_light; uniform mat3 u_rm; uniform ivec2 u_org, u_msz;
vec4 _fetch_wrap(ivec2 i) { return texelFetch(u_in, u_org + ivec2(pmod(i.x, u_msz.x), pmod(i.y, u_msz.y)), 0); }
vec4 _bil_wrap(vec2 s) {
  vec2 f = floor(s); vec2 t = s - f; ivec2 i = ivec2(f);
  return mix(mix(_fetch_wrap(i), _fetch_wrap(i + ivec2(1, 0)), t.x),
             mix(_fetch_wrap(i + ivec2(0, 1)), _fetch_wrap(i + ivec2(1, 1)), t.x), t.y);
}
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 nxy = (xy - u_in_sz * 0.5) / float(u_msz.y);
  float X = nxy.x / u_R, Y = nxy.y / u_R;
  float r2 = X * X + Y * Y;
  float Z = sqrt(max(0.0, 1.0 - r2));
  vec3 N = vec3(X, Y, -Z);
  vec3 M = N * u_rm;
  float lon = atan(M.x, -M.z);
  float lat = asin(clamp(M.y, -1.0, 1.0));
  vec2 uv = vec2((lon / 6.28318530718 + 0.5) * float(u_msz.x), (lat / 3.14159265359 + 0.5) * float(u_msz.y));
  vec4 tex = _bil_wrap(uv);
  float sh = 1.0 - u_light * (1.0 - clamp(0.35 + 0.65 * dot(N, vec3(-0.4, -0.5, 0.75)), 0.0, 1.0));
  float aa = clamp((1.0 - sqrt(r2)) * u_R * u_in_sz.y / 1.5, 0.0, 1.0);
  o = vec4(clamp(tex.rgb * sh, 0.0, 1.0), tex.a * aa);
}
