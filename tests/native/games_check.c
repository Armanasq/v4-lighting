/*
 * Checks the rules of the games from the inside: this file includes engine.c. games_scene_check.py builds and runs it, and says what is judged.
 * The referee here keeps a well of his own, a plain table of cells that is filled from the pieces alone and never
 * looks at the masks the game works with.
 */
#ifndef ENGINE
#define ENGINE "../../v4/native/engine.c"
#endif
#include ENGINE
#include <stdio.h>

static int failures;
static void judge(int ok, const char *what)
{
    printf("%s  %s\n", ok ? "PASS" : "FAIL", what);
    failures += !ok;
}
static int by_size(const void *a, const void *b) { return (*(const double *)a > *(const double *)b) - (*(const double *)a < *(const double *)b); }

/* ---- falling blocks ---- */

static int well[TALL][WIDE * DEEP];  /* 0 or 1 */
static int at_cell(const struct blocks *b, const struct way *w, int z, int out[4][2])  /* the cells of the piece: layer, place in it */
{
    const struct cells c = turned(b->above, b->now.kind, w->turn);
    int count = 0;
    for (int i = 0; i < 4; i++) {
        int one[2] = {b->above ? z : z + c.y[i], b->above ? w->a + c.x[i] + b->a * (w->b + c.y[i]) : w->a + c.x[i]}, known = 0;
        for (int j = 0; j < count; j++)
            known |= out[j][0] == one[0] && out[j][1] == one[1];
        if (!known)
            memcpy(out[count++], one, sizeof one);
        if (w->a + c.x[i] >= b->a || w->a + c.x[i] < 0 || (b->above && (w->b + c.y[i] >= b->b || w->b + c.y[i] < 0)))
            return -1;  /* outside */
    }
    return count;
}
static int all_free(const struct blocks *b, const struct way *w, int z)
{
    int c[4][2];
    const int n = at_cell(b, w, z, c);
    for (int i = 0; i < n; i++)
        if (c[i][0] < 0 || (c[i][0] < TALL && well[c[i][0]][c[i][1]]))
            return 0;
    return n > 0;
}

static void blocks_rules(int above, int games)
{
    static double lasted[4000];
    int overlaps = 0, floats = 0, wrong_lines = 0, wrong_wells = 0, wrong_ends = 0, through = 0, cleared = 0, pieces = 0, lines = 0, endings[4] = {0};
    char line[400];
    for (int game = 0; game < games; game++) {
        struct games *g = calloc(1, sizeof *g);
        struct blocks *b = &g->blocks;
        int own = 0;
        g->seed = hash((uint64_t)game, 11, 12);
        *b = (struct blocks){.above = above, .doing = OVER};
        memset(well, 0, sizeof well);
        next_blocks(g, b, 4.3);
        const double begin = b->since;
        const int cells = b->a * b->b;
        while (b->doing != OVER && b->count < 5000) {
            int c[4][2];
            const struct piece p = b->now;
            /* The whole way, 200 looks a second: between two layers it is in both. A turn or step counts from its start on. */
            for (double t = p.enter; t < p.land; t += .005) {
                int i = 0;
                while (i + 1 < p.ways && p.way[i + 1].at <= t)
                    i++;
                const double deep = above ? 0 : fallen(&p, t);
                through += !all_free(b, &p.way[i], p.top - (int)floor(deep)) || !all_free(b, &p.way[i], p.top - (int)ceil(deep - 1e-9));
            }
            const struct way *last = &p.way[p.ways - 1];
            const int n = at_cell(b, last, p.z, c);
            overlaps += !all_free(b, last, p.z);
            floats += p.z > 0 && all_free(b, last, p.z - 1);
            if (n < 1 || overlaps)
                break;
            for (int i = 0; i < n; i++)
                well[c[i][0]][c[i][1]] = 1;
            pieces++;
            const int before = b->lines;
            next_blocks(g, b, 4.3);  /* it lands */
            int full = 0;
            for (int z = 0; z < TALL; z++) {
                int have = 0;
                for (int i = 0; i < cells; i++)
                    have += well[z][i];
                if (have < cells)
                    continue;
                full++;
                memmove(well[z], well[z + 1], (size_t)(TALL - 1 - z) * sizeof *well);
                memset(well[TALL - 1], 0, sizeof *well);
                z--;
            }
            wrong_lines += b->lines - before != full;
            own += full;
            next_blocks(g, b, 4.3);  /* the lines go, the next one enters, or can't */
            int left = 0;
            for (int z = 0; z < TALL; z++)
                for (int i = 0; i < cells; i++) {
                    wrong_wells += well[z][i] != (int)(b->layer[z] >> i & 1);
                    left += well[z][i];
                }
            if (b->doing == OVER)
                wrong_ends += b->ending == CLEARED ? left > 0 || !full : all_free(b, &b->now.way[0], b->now.top);
        }
        lines += own;
        cleared += b->ending == CLEARED;
        endings[b->ending]++;
        lasted[game] = b->since - begin;
        free(g);
    }
    qsort(lasted, (size_t)games, sizeof *lasted, by_size);
    const double low = lasted[games / 10], half = lasted[games / 2], high = lasted[games * 9 / 10];
    int right = 0;
    for (int i = 0; i < games; i++)
        right += lasted[i] >= 60 && lasted[i] <= 240;
    snprintf(line, sizeof line, "blocks %s: %d games, %d pieces: %d overlaps, %d on nothing, %d times through others on the way", above ? "from above" : "from the side",
             games, pieces, overlaps, floats, through);
    judge(!overlaps && !floats && !through, line);
    snprintf(line, sizeof line, "blocks %s: %d lines, %d miscounted, %d cells other than the referee's", above ? "from above" : "from the side", lines, wrong_lines, wrong_wells);
    judge(!wrong_lines && !wrong_wells && lines > games, line);
    snprintf(line, sizeof line, "blocks %s: %d ends without a reason; endings %d %d %d, won %d", above ? "from above" : "from the side", wrong_ends, endings[0], endings[1], endings[2], cleared);
    judge(!wrong_ends && endings[0] > games / 5 && endings[1] > games / 5 && endings[2] > games / 5 && cleared > 0 && cleared < games / 10, line);
    snprintf(line, sizeof line, "blocks %s: a game lasts %.0f s, one in ten under %.0f and one in ten over %.0f; %.0f %% within 1 to 4 minutes", above ? "from above" : "from the side",
             half, low, high, 100. * right / games);
    judge(half >= 60 && half <= 240 && right * 10 >= games * 7, line);
}

/* ---- football ---- */

static void football_rules(int games)
{
    int lost_ball = 0, not_a_goal = 0, books = 0, faster = 0, jumps = 0, men = 0, nil = 0, wins[2] = {0}, *goals = calloc((size_t)games, sizeof *goals), good = 0;
    long passes = 0, arrived = 0;
    double *length = calloc((size_t)games, sizeof *length), *score = calloc((size_t)games, sizeof *score);
    char text[600];
    for (int n = 0; n < games; n++) {
        struct games *g = calloc(1, sizeof *g);
        struct football *m = &g->football;
        g->seed = hash((uint64_t)n, 3, 175);
        new_match(g, m);
        int mine[2] = {0}, waiting = -1;  /* the score that the referee keeps; which side a pass is on its way to */
        while (m->stage != WHISTLE && g->clock < 600) {
            const struct football was = *m;
            g->clock += BEAT;
            next_beat(g, m);
            const struct ball *b = &m->ball;
            const double mid = fabs(b->y - PITCH_WIDE / 2);
            lost_ball += !(b->x >= -.7 && b->x <= PITCH_LONG + .7 && b->y >= 0 && b->y <= PITCH_WIDE && b->z >= 0 && b->z < 9) || ((b->x < 0 || b->x > PITCH_LONG) && m->stage != SCORED);
            if (m->stage == SCORED && was.stage == PLAYING) {
                mine[b->x < PITCH_LONG / 2]++;
                not_a_goal += (b->x > 0 && b->x < PITCH_LONG) || mid >= MOUTH || b->z >= 2.2 || was.owner >= 0;
            }
            books += m->score[0] != mine[0] || m->score[1] != mine[1];
            const int kicked = m->shots != was.shots || m->passes != was.passes || m->steals != was.steals;
            if (m->stage == PLAYING && was.stage == PLAYING && m->owner < 0 && was.owner < 0 && !kicked)
                faster += hypot(b->vx, b->vy) > hypot(was.ball.vx, was.ball.vy) + 1e-9;
            if (m->stage != KICKOFF || was.stage == KICKOFF)
                jumps += hypot(b->x - was.ball.x, b->y - was.ball.y) > .4;
            for (int j = 0; j < MEN; j++) {
                const struct man *p = &m->man[j], *q = &was.man[j];
                men += !(p->x >= 0 && p->x <= PITCH_LONG && p->y >= 0 && p->y <= PITCH_WIDE) || (was.stage != SCORED && hypot(p->x - q->x, p->y - q->y) > 9 * BEAT);
            }
            if (m->passes > was.passes) {
                passes++;
                waiting = m->last / SIDE;
            } else if (waiting >= 0 && m->owner >= 0) {
                arrived += m->owner / SIDE == waiting;
                waiting = -1;
            }
        }
        length[n] = g->clock;
        good += g->clock >= 90 && g->clock <= 140;
        score[n] = goals[n] = mine[0] + mine[1];
        nil += !goals[n];
        if (mine[0] != mine[1])
            wins[mine[1] > mine[0]]++;
        free(g);
    }
    qsort(length, (size_t)games, sizeof *length, by_size);
    qsort(score, (size_t)games, sizeof *score, by_size);
    snprintf(text, sizeof text, "%d matches: the ball %d times off the pitch, %d times faster by itself, %d jumps; %d times a man off the pitch or too fast", games, lost_ball, faster, jumps, men);
    judge(!lost_ball && !faster && !jumps && !men, text);
    snprintf(text, sizeof text, "%d goals that were none, %d moments with a wrong score", not_a_goal, books);
    judge(!not_a_goal && !books, text);
    snprintf(text, sizeof text, "%ld passes, %.0f %% came to a man of the same side", passes, 100. * arrived / passes);
    judge(2 * arrived >= passes, text);
    snprintf(text, sizeof text, "matches of %.0f to %.0f s, %d %% within 90 to 140; goals: %.0f in the middle one, %.0f at most, %d without; won by the left side %d, by the right %d",
             length[0], length[games - 1], 100 * good / games, score[games / 2], score[games - 1], nil, wins[0], wins[1]);
    judge(good >= .9 * games && score[games / 2] >= 3 && score[games / 2] <= 7 && nil <= .05 * games && wins[0] > .4 * (wins[0] + wins[1]) && wins[1] > .4 * (wins[0] + wins[1]), text);
    free(goals);
    free(length);
    free(score);
}

static void penalty_rules(int games)
{
    int wrong_result = 0, wrong_end = 0, wrong_winner = 0, turns = 0, results[3] = {0}, longest = 0, shots = 0;
    char text[600];
    for (int n = 0; n < games; n++) {
        struct games *g = calloc(1, sizeof *g);
        struct penalties *p = &g->penalties;
        g->seed = hash((uint64_t)n, 4, 175);
        int in[2] = {0}, done[2] = {0}, last = -1;
        for (;;) {
            next_penalty(g, p);
            /* The rule: over as soon as one side can't be caught in its first five, after that when a pair of shots is unequal. */
            const int ahead = in[0] - in[1], rest[2] = {5 - done[0], 5 - done[1]};
            const int decided = done[0] <= 5 && done[1] <= 5 ? ahead > rest[1] || -ahead > rest[0] : done[0] == done[1] && ahead;
            wrong_end += decided != p->over;
            if (p->over || done[0] + done[1] > 38) {
                wrong_winner += !ahead || p->winner != (ahead < 0);
                break;
            }
            turns += p->team == last;
            last = p->team;
            done[p->team]++;
            results[p->result]++;
            shots++;
            const int outside = fabs(p->aim) > 1 || p->height > 1;
            wrong_result += (p->result == IN && outside) || (p->result == HELD && fabs(p->aim - p->leap) > .25) || !(p->shot > p->since && p->until > p->shot + 1);
            in[p->team] += p->result == IN;
        }
        if (done[0] + done[1] > longest)
            longest = done[0] + done[1];
        free(g);
    }
    snprintf(text, sizeof text, "%d shoot-outs: %d ended too early or too late, %d with a wrong winner, %d times out of turn, %d results that don't fit where ball and keeper went", games, wrong_end, wrong_winner, turns, wrong_result);
    judge(!wrong_end && !wrong_winner && !turns && !wrong_result, text);
    snprintf(text, sizeof text, "%d shots: %.0f %% in, %.0f %% held, %.0f %% wide; the longest had %d", shots, 100. * results[IN] / shots, 100. * results[HELD] / shots, 100. * results[WIDE_OF_IT] / shots, longest);
    judge(results[IN] >= .68 * shots && results[IN] <= .82 * shots, text);
}

/* ---- the snake, the wall, table tennis ---- */

static struct v4e *a_desk(uint64_t seed)  /* one keyboard, 22 x 6 */
{
    struct v4e *e = calloc(1, sizeof *e + sizeof(struct games));
    e->games = (struct games *)(e + 1);
    e->look.value[V4E_SPREAD] = 1;
    e->look.count = 6;
    e->games->field[0].wide = 21;
    e->games->field[0].high = 5.25;
    e->games->seed = seed;
    return e;
}
static void lengths(const char *name, double *all, int games)
{
    char text[200];
    int good = 0;
    for (int i = 0; i < games; i++)
        good += all[i] >= 60 && all[i] <= 240;
    qsort(all, (size_t)games, sizeof *all, by_size);
    snprintf(text, sizeof text, "%s: a game lasts %.0f s, one in ten under %.0f and one in ten over %.0f; %d %% within 1 to 4 minutes", name, all[games / 2], all[games / 10], all[games * 9 / 10], 100 * good / games);
    judge(all[games / 2] >= 60 && all[games / 2] <= 240 && good >= .7 * games, text);
}

static void snake_rules(int games)
{
    int jumps = 0, bites = 0, sizes = 0, too_early = 0, won = 0;
    long steps = 0;
    double *all = calloc((size_t)games, sizeof *all);
    char text[300];
    struct v4e *e = a_desk(hash(1, 5, 175));
    struct games *g = e->games;
    struct snake *s = &g->snake;
    next_snake(e, g, s);
    for (int n = 0; n < games; n++) {
        static int mine[4 * BOARD];  /* the cells that the referee has seen the head on, the newest first */
        const double begin = s->begin;
        int length = 3, owed = 0;
        for (int i = 0; i < 3; i++)
            mine[i] = s->body[i];
        for (;;) {
            const int food = s->food, feast = s->feast;
            next_snake(e, g, s);
            length += owed > 0;
            if (s->dead) {
                int ways = 0;
                for (int c = 0; c < s->wide * s->high; c++) {
                    int free_ = abs(c % s->wide - mine[0] % s->wide) + abs(c / s->wide - mine[0] / s->wide) == 1;
                    for (int i = 0; i < length - 1; i++)
                        free_ &= mine[i] != c;
                    ways += free_;
                }
                length -= owed > 0;
                too_early += s->dead == 1 ? ways > 0 : length < .85 * s->wide * s->high;
                won += s->dead == 2;
                break;
            }
            const int head = s->body[0];
            owed -= owed > 0;
            jumps += head >= s->wide * s->high || abs(head % s->wide - mine[0] % s->wide) + abs(head / s->wide - mine[0] / s->wide) != 1;
            for (int i = 0; i < length - 1; i++)
                bites += mine[i] == head;
            memmove(mine + 1, mine, (size_t)length * sizeof *mine);
            mine[0] = head;
            sizes += s->length != length;
            for (int i = 0; i < length && i < s->length; i++)
                sizes += s->body[i] != mine[i];
            if (head == food)
                owed += feast ? 4 : 1;
            steps++;
        }
        all[n] = s->until - begin;
        next_snake(e, g, s);
    }
    snprintf(text, sizeof text, "snake: %d games, %ld steps: %d jumps, %d times over itself, %d times of a wrong length or place", games, steps, jumps, bites, sizes);
    judge(!jumps && !bites && !sizes, text);
    snprintf(text, sizeof text, "snake: %d ends without a reason; %d of %d games won", too_early, won, games);
    judge(!too_early && won > 0 && won <= .15 * games, text);
    lengths("snake", all, games);
    free(all);
    free(e);
}

static void wall_rules(int games)
{
    int ghosts = 0, through = 0, inside_ = 0, out = 0, wrong_end = 0, cleared = 0, longest = 0;
    long bricks = 0;
    double *all = calloc((size_t)games, sizeof *all);
    char text[300];
    struct v4e *e = a_desk(hash(1, 6, 175));
    struct games *g = e->games;
    struct wall *w = &g->wall;
    new_wall(e, g, w, 0);
    for (int n = 0; n < games; n++) {
        const double begin = w->since;
        int lost = 0, dry = 0;
        while (w->end != 1) {
            static struct wall was;
            was = *w;
            next_moment(e, g, w);
            int left = 0, broke = 0, flying = 0;
            for (int c = 0; c < w->wide * w->high && w->walls == was.walls; c++) {
                left += w->brick[c] > 0;
                if (!was.brick[c] || w->brick[c])
                    continue;
                broke++;
                int near = 0, turned_ = 0;
                for (int i = 0; i < BALLS; i++)
                    if (was.flying[i] && fabs(w->ball[i].x - c % w->wide) <= .51 && fabs(w->ball[i].y - c / w->wide) <= .81) {
                        near = 1;
                        turned_ |= w->ball[i].vx * was.ball[i].vx < 0 || w->ball[i].vy * was.ball[i].vy < 0;
                    }
                ghosts += !near;
                through += near && !turned_;
            }
            for (int i = 0; i < BALLS; i++) {
                const struct ball *b = &w->ball[i];
                flying += w->flying[i];
                if (!w->flying[i] || w->walls != was.walls)
                    continue;
                out += !(b->x >= -1.6 && b->x <= w->wide - .6 && b->y >= -.4 && b->y <= w->high - .6) || hypot(b->vx, b->vy) > 16.1;
                const int x = (int)floor(b->x + .5), y = (int)floor(b->y + .5);
                inside_ += w->serve <= 0 && !w->end && was.flying[i] && x >= 0 && x < w->wide && y >= 0 && y < w->high && w->brick[x + w->wide * y] > 0;
            }
            bricks += broke;
            dry = broke || w->end ? 0 : dry + 1;
            longest = dry > longest ? dry : longest;
            lost += !w->end && was.serve <= 0 && w->serve > 0 && w->walls == was.walls;  /* another one is served */
            if (w->end == 2 && was.end != 2) {
                cleared++;
                wrong_end += left > 0;
            } else if (w->end == 1) {
                wrong_end += lost != 2 || flying > 0 || left == 0;
            }
        }
        all[n] = w->clock - begin;
        while (w->end == 1)
            next_moment(e, g, w);
    }
    snprintf(text, sizeof text, "wall: %d games, %ld bricks: %d broke without a ball at them, %d didn't turn it back, %d times a ball in a brick that stands, %d times outside or too fast", games, bricks, ghosts, through, inside_, out);
    judge(!ghosts && !through && !inside_ && !out, text);
    snprintf(text, sizeof text, "wall: %d ends without a reason; %.1f walls broken in a game; the longest without a brick %.0f s", wrong_end, (double)cleared / games, longest * BEAT);
    judge(!wrong_end && cleared >= games && longest * BEAT <= 45, text);
    lengths("wall", all, games);
    free(all);
    free(e);
}

static void rally_rules(int games)
{
    int apart = 0, falls = 0, net = 0, bounces = 0, wrong_point = 0, wrong_end = 0, wrong_side = 0;
    long shots = 0, points = 0;
    double *all = calloc((size_t)games, sizeof *all);
    char text[300];
    struct v4e *e = a_desk(hash(1, 7, 175));
    struct games *g = e->games;
    struct rally *r = &g->rally;
    r->next = NEW_MATCH;
    next_flight(g, r);
    for (int n = 0; n < games; n++) {
        const double begin = r->since;
        const int first = r->side;
        int mine[2] = {0}, played = 0, hitter = r->side, fair = 0, done = 0;
        while (!done) {
            const enum after next = r->next;
            const int before = r->flights, striker = r->side;
            const double moment = r->until;
            next_flight(g, r);
            const struct flight *a = &r->flight[(r->flights + FLIGHTS - 1) % FLIGHTS], *was = &r->flight[(r->flights + FLIGHTS - 2) % FLIGHTS];
            if (next == STRUCK || next == BOUNCED || next == IN_NET) {
                double y0, y1, y2, h = (a->end - a->begin) / 8;
                apart += r->flights != before + 1 || hypot(a->x0 - was->x1, a->y0 - was->y1) > 1e-9 || fabs(a->begin - moment) > 1e-9;
                arc(a, a->begin + h, &y0);
                arc(a, a->begin + 2 * h, &y1);
                arc(a, a->begin + 3 * h, &y2);
                falls += fabs((y2 - 2 * y1 + y0) / (h * h) - 38) > .01;  /* it falls the same all the time */
            }
            if (next == STRUCK) {
                const int way = striker ? -1 : 1;
                double y;
                shots++;
                hitter = striker;
                fair = way * (a->x1 - 10) > 0 && way * (a->x1 - 10) <= 8 && fabs(a->y1 - 4) < 1e-9;  /* it comes down on the other half */
                bounces += (r->next == BOUNCED) != fair;
                if (fair) {
                    arc(a, a->begin + (a->end - a->begin) * (10 - a->x0) / (a->x1 - a->x0), &y);
                    net += y > 4 - 1.1;
                }
            } else if (next == POINT) {
                const int wins = fair ? hitter : 1 - hitter;  /* a fair one that was not hit back, or one that was not fair */
                mine[wins]++;
                played++;
                points++;
                wrong_point += r->score[0] != mine[0] || r->score[1] != mine[1];
                const int over_ = (mine[0] >= 11 || mine[1] >= 11) && abs(mine[0] - mine[1]) >= 2;
                wrong_end += (r->next == NEW_MATCH) != over_;
                wrong_side += !over_ && r->side != (played / 2 + first) % 2;
                done = r->next == NEW_MATCH;
            }
        }
        all[n] = r->until - begin;
        next_flight(g, r);
    }
    snprintf(text, sizeof text, "table tennis: %d matches, %ld shots: %d jumps, %d flights that fall wrong, %d good ones through the net, %d wrong bounces", games, shots, apart, falls, net, bounces);
    judge(!apart && !falls && !net && !bounces, text);
    snprintf(text, sizeof text, "table tennis: %ld points: %d for the wrong side, %d matches ended wrong, %d served by the wrong one; %.1f shots a point", points, wrong_point, wrong_end, wrong_side, (double)shots / points);
    judge(!wrong_point && !wrong_end && !wrong_side, text);
    lengths("table tennis", all, games);
    free(all);
    free(e);
}

int main(int argc, char **argv)  /* how many games; 1000 if not said */
{
    const int games = argc > 1 ? atoi(argv[1]) : 1000;
    if (games < 1 || games > 4000)
        return 2;
    blocks_rules(0, games);
    blocks_rules(1, games);
    football_rules(games);
    penalty_rules(games);
    snake_rules(games);
    wall_rules(games);
    rally_rules(games);
    return failures > 0;
}
