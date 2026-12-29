// Only URLs listed in _routes.json reach this Pages Worker.
export default {
  async fetch(request, env) {
    return env.API.fetch(request);
  },
};
