//#use noise
//#use sampling
uniform float u_s, u_jit, u_edge;
uniform int u_seed;

ivec2 voronoi_cell(vec2 xy, out vec2 best_site) {
  int ci = int(floor(xy.x / u_s)) + 1;
  int cj = int(floor(xy.y / u_s)) + 1;
  uint sd = uint(u_seed);
  float best_d = 1e18;
  ivec2 best_id = ivec2(0);
  best_site = xy;
  for (int dj = -1; dj <= 1; dj++) {
    for (int di = -1; di <= 1; di++) {
      int ii = ci + di;
      int jj = cj + dj;
      float jx = (n_rnd(ivec2(ii, jj), sd) - 0.5) * u_jit;
      float jy = (n_rnd(ivec2(ii, jj), sd + 1u) - 0.5) * u_jit;
      vec2 site = (vec2(float(ii), float(jj)) + 0.5) * u_s - u_s + vec2(jx, jy);
      vec2 diff = xy - site;
      float d = dot(diff, diff);
      if (d < best_d) {
        best_d = d;
        best_id = ivec2(ii, jj);
        best_site = site;
      }
    }
  }
  return best_id;
}

void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 site;
  ivec2 id_c = voronoi_cell(xy, site);
  vec4 col = bil_rep(site);
  if (u_edge > 0.0) {
    vec2 dummy;
    ivec2 id_l = voronoi_cell(xy - vec2(1.0, 0.0), dummy);
    ivec2 id_t = voronoi_cell(xy - vec2(0.0, 1.0), dummy);
    if (id_c != id_l || id_c != id_t) {
      col.rgb *= (1.0 - u_edge);
    }
  }
  o = col;
}
