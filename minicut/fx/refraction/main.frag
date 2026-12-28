//#use sampling
uniform sampler2D u_nz;
uniform float u_k, u_sp;

float _nz(ivec2 p) {
  ivec2 n = ivec2(u_in_sz);
  ivec2 q = clamp(p, ivec2(0), n - 1);
  return texelFetch(u_nz, q, 0).r;
}

void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  ivec2 ip = ivec2(xy);
  float gx = (_nz(ip + ivec2(1, 0)) - _nz(ip - ivec2(1, 0))) * 0.5;
  float gy = (_nz(ip + ivec2(0, 1)) - _nz(ip - ivec2(0, 1))) * 0.5;
  vec2 g = vec2(gx, gy) * u_k;
  float r = bil(xy + g * (1.0 + u_sp)).b;
  float gr = bil(xy + g).g;
  float b = bil(xy + g * (1.0 - u_sp)).r;
  float a = fetch(ip).a;
  o = vec4(b, gr, r, a);
}
