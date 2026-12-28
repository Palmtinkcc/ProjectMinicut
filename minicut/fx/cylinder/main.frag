//#use sampling
uniform sampler2D u_msk; uniform float u_R, u_ry, u_light; uniform ivec2 u_org, u_msz;
vec4 _fm(ivec2 i) { return texelFetch(u_in, u_org + ivec2(rfl(i.x, u_msz.x), rfl(i.y, u_msz.y)), 0); }
vec4 _bm(vec2 s) { vec2 f = floor(s); vec2 t = s - f; ivec2 i = ivec2(f);
  return mix(mix(_fm(i), _fm(i + ivec2(1, 0)), t.x), mix(_fm(i + ivec2(0, 1)), _fm(i + ivec2(1, 1)), t.x), t.y); }
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 nxy = (xy - u_in_sz * 0.5) / float(u_msz.y);
  float X = clamp(nxy.x / u_R, -1.0, 1.0);
  float ang = asin(X) + u_ry;
  float u = fmodp(ang / 6.28318530718, 1.0);
  float yy = (nxy.y / (u_R * 2.6) + 0.5) * float(u_msz.y);
  vec4 tex = _bm(vec2(u * float(u_msz.x), yy));
  vec3 N = vec3(X, 0.0, -sqrt(max(0.0, 1.0 - X * X)));
  float sh = 1.0 - u_light * (1.0 - clamp(0.35 + 0.65 * dot(N, vec3(-0.4, -0.5, 0.75)), 0.0, 1.0));
  float a = texture(u_msk, v_uv).r;
  o = vec4(clamp(tex.rgb * sh, 0.0, 1.0), tex.a * a);
}
