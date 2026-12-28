//#use noise
//#use sampling
uniform float u_a;
uniform int u_t, u_seed;

void main() {
  ivec2 ip = ivec2(gl_FragCoord.xy);
  ivec2 n = ivec2(u_in_sz);
  int tx = ip.x / u_t;
  int ty = ip.y / u_t;
  uint sd = uint(u_seed);
  float r0 = n_rnd(ivec2(tx, ty), sd);
  vec4 c = texelFetch(u_in, clamp(ip, ivec2(0), n - 1), 0);
  if (r0 > u_a * 0.35) {
    o = c;
    return;
  }
  int k = int(floor(n_rnd(ivec2(tx, ty), sd + 1u) * 5.0)) % 5;
  if (k == 0) {
    int sx = int(floor(n_rnd(ivec2(tx, ty), sd + 2u) * float(max(1, n.x - u_t))));
    int sy = int(floor(n_rnd(ivec2(tx, ty), sd + 3u) * float(max(1, n.y - u_t))));
    ivec2 sp = clamp(ivec2(sx + (ip.x - tx * u_t), sy + (ip.y - ty * u_t)), ivec2(0), n - 1);
    o = texelFetch(u_in, sp, 0);
  } else if (k == 1) {
    o = vec4(c.g, c.b, c.r, c.a);
  } else if (k == 2) {
    vec3 rc = vec3(
      n_rnd(ivec2(tx, ty), sd + 4u),
      n_rnd(ivec2(tx, ty), sd + 5u),
      n_rnd(ivec2(tx, ty), sd + 6u)
    );
    o = vec4(rc, c.a);
  } else if (k == 3) {
    if (((ip.x - tx * u_t) & 1) == 0) {
      o = vec4(1.0 - c.rgb, c.a);
    } else {
      o = c;
    }
  } else {
    int ry = ty * u_t + ((ip.y - ty * u_t) & 1);
    o = texelFetch(u_in, clamp(ivec2(ip.x, ry), ivec2(0), n - 1), 0);
  }
}
