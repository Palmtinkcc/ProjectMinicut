//#use sampling
//#use noise
uniform int u_off, u_seed; uniform float u_burst; uniform float u_sh[512];
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  int y = int(xy.y);
  int ry = pmod(y - u_off, int(u_in_sz.y));
  float sh = u_sh[y];
  vec4 c = bil(vec2(fmodp(xy.x - sh, u_in_sz.x), float(ry)));
  float st = n_rnd(ivec2(xy), uint(u_seed));
  vec3 f = mix(c.rgb, vec3(st), u_burst * 0.5);
  f = mix(f, vec3(lum(f)), u_burst * 0.6);
  o = vec4(clamp(f, 0.0, 1.0), c.a);
}
