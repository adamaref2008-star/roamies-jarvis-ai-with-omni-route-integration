package dev.skyforge.ai.heart;

import dev.skyforge.ai.forge.Blueprint;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.deploy.StoredSuit;
import dev.skyforge.net.BeamPayload;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.power.SuitData;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.resources.ResourceKey;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.level.TicketType;
import net.minecraft.sounds.SoundSource;
import net.minecraft.util.Mth;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.damagesource.DamageTypes;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.OwnableEntity;
import net.minecraft.world.entity.decoration.ArmorStand;
import net.minecraft.world.entity.monster.Enemy;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.entity.projectile.ProjectileUtil;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.entity.PartEntity;
import net.neoforged.neoforge.event.server.ServerStoppedEvent;
import net.neoforged.neoforge.event.tick.ServerTickEvent;
import net.neoforged.neoforge.network.PacketDistributor;

/**
 * The House Party Protocol: every suit its owner has comes flying, fights what it is told to, and goes back to where it stood.
 * The suits are the real ones. Each remembers its place by itself (see ParkedSuit.home), so a crash or a log-out in the middle loses nothing.
 */
public final class Party {
   /** The one core strong enough to run a whole house of suits. */
   public static final String CORE = "ready_legion";
   private static final int MOST = 24, REACH = 48;
   private static final Map<UUID, Squad> SQUADS = new HashMap<>();
   private static final List<Trip> TRIPS = new ArrayList<>();

   private Party() {
   }

   /** Where a suit belongs. {@code hangar}: folded away in its owner's store, not standing anywhere. */
   public record Home(ResourceLocation level, Vec3 at, float yaw, boolean hangar) {
      static Home of(ParkedSuit s) {
         return new Home(s.level().dimension().location(), s.position(), s.getYRot(), false);
      }

      CompoundTag save() {
         CompoundTag t = new CompoundTag();
         t.putString("level", level.toString());
         t.putDouble("x", at.x);
         t.putDouble("y", at.y);
         t.putDouble("z", at.z);
         t.putFloat("yaw", yaw);
         t.putBoolean("hangar", hangar);
         return t;
      }

      static Home load(CompoundTag t) {
         ResourceLocation l = ResourceLocation.tryParse(t.getString("level"));
         return l == null ? null : new Home(l, new Vec3(t.getDouble("x"), t.getDouble("y"), t.getDouble("z")), t.getFloat("yaw"), t.getBoolean("hangar"));
      }
   }

   private static final class Unit {
      ParkedSuit s;
      int n, reload, dive, aim;
      Vec3 speed = Vec3.ZERO;
      LivingEntity foe;
   }

   private static final class Squad {
      final List<Unit> units = new ArrayList<>();
      final Map<Calls.Spot, Integer> away = new HashMap<>();
      LivingEntity target;
      boolean all;
      int age, quiet;
   }

   private static final class Trip {
      ParkedSuit s;
      Vec3 from;
      int t, wait, length;
      boolean far;
   }

   static void listen() {
      NeoForge.EVENT_BUS.addListener((ServerTickEvent.Post e) -> tick(e.getServer()));
      NeoForge.EVENT_BUS.addListener((ServerStoppedEvent e) -> {
         SQUADS.clear();
         TRIPS.clear();
      });
   }

   // ---- who may, and what was said ----

   public static boolean able(LivingEntity e) {
      return CORE.equals(SuitHelper.socket(e).get(Forge.CORE_ID.get())) || CORE.equals(Heart.get(e).get(Forge.CORE_ID.get()));
   }

   /** One word from the key or the assistant: key, on, off, all, that, or the name of a kind of creature. */
   public static String asked(ServerPlayer p, String what) {
      String w = what.toLowerCase(Locale.ROOT).strip().replaceAll("^(the|every|all the|all) +", "");
      Squad sq = SQUADS.get(p.getUUID());
      if (List.of("off", "home", "stop", "back", "dismiss").contains(w)) {
         return sq == null ? "No suits are out" : dismiss(p, "Protocol over. " + sq.units.size() + " suits are flying home");
      }
      if (p.isSpectator() || !p.isAlive()) {
         return "Not now";
      }
      if (!able(p)) {
         return "The House Party Protocol takes a Legion Core, in your heart slot or in your suit";
      }
      int made = Made.count(p);
      if (made < Made.PARTY) {
         return "The House Party Protocol opens once you have made " + Made.PARTY + " suits. You have made " + made;
      }
      boolean first = sq == null;
      if (first) {
         sq = muster(p);
         if (sq == null) {
            return "No other suits to call. Hold R to step out of one, or put some on suit stands";
         }
      }
      int n = sq.units.size() + sq.away.size();
      String called = first ? "House Party Protocol: " + n + (n == 1 ? " suit is" : " suits are") + " coming. " : "";
      LivingEntity seen = looked(p);
      if (w.equals("key")) {
         w = seen != null ? "that" : first ? "on" : "everything";
      }
      if (w.isEmpty() || w.equals("on") || w.equals("come") || w.equals("call")) {
         return first ? called + "Look at a target and press the key again" : n + " suits are with you";
      }
      sq.quiet = 0;
      if (w.equals("that") || w.equals("this") || w.equals("it") || w.equals("target")) {
         if (seen == null) {
            return called + "Look straight at the target first";
         }
         sq.target = seen;
         sq.all = false;
         return called + "Attacking " + seen.getName().getString();
      }
      if (List.of("everything", "all", "hostile", "hostiles", "mobs", "monsters", "enemies", "hostile mobs").contains(w)) {
         sq.all = true;
         sq.target = null;
         return called + "Attacking everything hostile";
      }
      String one = w.replace(' ', '_'), less = one.endsWith("s") ? one.substring(0, one.length() - 1) : one;
      LivingEntity near = p.serverLevel().getEntitiesOfClass(LivingEntity.class, p.getBoundingBox().inflate(64), e -> fair(p, e) && named(e, one, less))
         .stream().min(Comparator.comparingDouble(p::distanceToSqr)).orElse(null);
      if (near == null) {
         return called + "No " + w + " close enough";
      }
      sq.target = near;
      sq.all = false;
      return called + "Attacking the " + near.getName().getString();
   }

   private static boolean named(LivingEntity e, String one, String less) {
      String id = BuiltInRegistries.ENTITY_TYPE.getKey(e.getType()).getPath(), name = e.getName().getString().toLowerCase(Locale.ROOT).replace(' ', '_');
      return id.equals(one) || id.equals(less) || name.equals(one) || name.equals(less);
   }

   /** What may be attacked at all: never its owner, their animals, their guards or any suit. */
   private static boolean fair(ServerPlayer p, LivingEntity e) {
      return e != null && e != p && e.isAlive() && !e.isRemoved() && e.level() == p.level() && !(e instanceof ArmorStand) && !e.isAlliedTo(p)
         && !(e instanceof OwnableEntity o && p.getUUID().equals(o.getOwnerUUID()))
         && !(e instanceof Player other && (other.isSpectator() || other.isCreative() || !p.canHarmPlayer(other)));
   }

   private static LivingEntity looked(ServerPlayer p) {
      Vec3 from = p.getEyePosition(), to = from.add(p.getViewVector(1).scale(64));
      HitResult wall = p.level().clip(new ClipContext(from, to, ClipContext.Block.COLLIDER, ClipContext.Fluid.NONE, p));
      to = wall.getType() == HitResult.Type.MISS ? to : wall.getLocation();
      var hit = ProjectileUtil.getEntityHitResult(p, from, to, p.getBoundingBox().expandTowards(to.subtract(from)).inflate(1), e -> e.isPickable() && !(e instanceof ArmorStand), from.distanceToSqr(to));
      Entity e = hit == null ? null : hit.getEntity() instanceof PartEntity<?> part ? part.getParent() : hit.getEntity();
      return e instanceof LivingEntity l && fair(p, l) ? l : null;
   }

   // ---- coming together ----

   private static Squad muster(ServerPlayer p) {
      Squad sq = new Squad();
      for (ServerLevel level : p.server.getAllLevels()) {
         for (ParkedSuit s : List.copyOf(level.getEntities(dev.skyforge.ai.gear.Gear.PARKED.get(), s -> p.getUUID().equals(s.owner()) && s.ghost == 0 && s.suit() != null && (!s.busy || travelling(s) || Sentry.on(s))))) {
            if (sq.units.size() < MOST) {
               enlist(p, sq, s);
            }
         }
      }
      for (Calls.Spot spot : Calls.spots(p)) {             // the ones in places that aren't loaded
         ServerLevel there = p.server.getLevel(ResourceKey.create(Registries.DIMENSION, spot.level()));
         if (there != null && there.getEntity(spot.suit()) == null && sq.units.size() + sq.away.size() < MOST) {
            there.getChunkSource().addRegionTicket(TicketType.PORTAL, new ChunkPos(spot.at()), 3, spot.at());
            sq.away.put(spot, 0);
         }
      }
      SuitData d = PowerSystem.data(p);
      for (StoredSuit kept : List.copyOf(d.hangar)) {
         if (sq.units.size() + sq.away.size() >= MOST) {
            break;
         }
         ParkedSuit s = ParkedSuit.make(p, entry(p, sq.units.size()), p.getYRot());
         kept.pieces.forEach((slot, stack) -> s.setItemSlot(slot, stack));
         s.home = new Home(p.level().dimension().location(), s.position(), 0, true);
         s.busy = true;
         if (s.suit() != null && p.level().addFreshEntity(s)) {
            d.hangar.remove(kept);
            enlist(p, sq, s);
         }
      }
      if (sq.units.isEmpty() && sq.away.isEmpty()) {
         return null;
      }
      SQUADS.put(p.getUUID(), sq);
      PowerSystem.sound(p, ModContent.CORE_ON.get(), 1, 0.7F);
      PowerSystem.sound(p, ModContent.THRUSTER_START.get(), 1, 0.7F);
      return sq;
   }

   /** Somewhere on the horizon, each from its own side. */
   private static Vec3 entry(ServerPlayer p, int n) {
      return p.position().add(Vec3.directionFromRotation(0, p.getYRot() + 180 + n * 137.5F).scale(34)).add(0, 18 + n % 4 * 3, 0);
   }

   private static void enlist(ServerPlayer p, Squad sq, ParkedSuit one) {
      TRIPS.removeIf(t -> t.s == one);
      Sentry.drop(one);
      ParkedSuit s = one;
      if (s.home == null) {
         s.home = Home.of(s);
      }
      s.busy = true;
      if (s.level() != p.level() || s.distanceToSqr(p) > 52 * 52) {
         ParkedSuit here = move(s, p.serverLevel(), entry(p, sq.units.size()), p.getYRot());
         if (here == null) {
            s.rest();
            return;
         }
         s = here;
      }
      lift(s);
      Unit u = new Unit();
      u.s = s;
      u.n = sq.units.size();
      u.reload = 10 + u.n * 3 % 20;
      u.dive = 60 + u.n * 37 % 90;
      sq.units.add(u);
   }

   static void lift(ParkedSuit s) {
      s.busy = true;
      s.setNoGravity(true);
      s.noPhysics = true;
      s.state(ParkedSuit.FLYING);
   }

   /** The same suit in another place: a new stand gets the pieces, the old one is gone in the same tick. Null if the world refused. */
   private static ParkedSuit move(ParkedSuit s, ServerLevel to, Vec3 at, float yaw) {
      ParkedSuit here = ParkedSuit.copy(s, to, at, yaw);
      for (EquipmentSlot slot : SuitHelper.ARMOR) {
         here.setItemSlot(slot, s.getItemBySlot(slot).copy());
      }
      here.busy = true;
      here.home = s.home;
      if (!to.addFreshEntity(here)) {
         return null;
      }
      for (EquipmentSlot slot : SuitHelper.ARMOR) {
         s.setItemSlot(slot, ItemStack.EMPTY);
      }
      Calls.forget(s);
      s.home = null;
      s.discard();
      return here;
   }

   // ---- what the rest of the mod asks ----

   static boolean flying(ParkedSuit s) {
      return travelling(s) || Sentry.on(s) || SQUADS.values().stream().anyMatch(q -> q.units.stream().anyMatch(u -> u.s == s));
   }

   private static boolean travelling(ParkedSuit s) {
      return TRIPS.stream().anyMatch(t -> t.s == s);
   }

   /** Its owner calls this one to wear it: it leaves the party. */
   static void release(ParkedSuit s) {
      TRIPS.removeIf(t -> t.s == s);
      Sentry.drop(s);
      SQUADS.values().forEach(q -> q.units.removeIf(u -> u.s == s));
      s.home = null;
   }

   static String dismiss(ServerPlayer p, String say) {
      Squad sq = SQUADS.remove(p.getUUID());
      if (sq != null) {
         disband(sq);
      }
      return say;
   }

   private static void disband(Squad sq) {
      int n = 0;
      for (Unit u : sq.units) {
         if (!u.s.isRemoved()) {
            home(u.s, n++ * 4);
         }
      }
   }

   /** Sends one back to where it belongs. */
   static void home(ParkedSuit s, int wait) {
      if (s.home == null || travelling(s)) {
         return;
      }
      Trip t = new Trip();
      t.s = s;
      t.wait = wait;
      s.busy = true;
      TRIPS.add(t);
   }

   // ---- suit stands ----

   /** Is a suit already on its way to this spot? */
   static boolean expected(ServerLevel level, BlockPos pos) {
      ResourceLocation here = level.dimension().location();
      return TRIPS.stream().anyMatch(t -> at(t.s.home, here, pos)) || SQUADS.values().stream().anyMatch(q -> q.units.stream().anyMatch(u -> at(u.s.home, here, pos)));
   }

   private static boolean at(Home h, ResourceLocation level, BlockPos pos) {
      return h != null && !h.hangar && h.level.equals(level) && BlockPos.containing(h.at).equals(pos);
   }

   /** Fills empty stands with suits that stand about, then with stored ones. Says how many are coming. */
   static int fill(ServerPlayer p, List<BlockPos> stands) {
      ServerLevel level = p.serverLevel();
      List<ParkedSuit> free = new ArrayList<>(level.getEntities(dev.skyforge.ai.gear.Gear.PARKED.get(), s -> p.getUUID().equals(s.owner()) && !s.busy && s.ghost == 0 && s.suit() != null
         && !(level.getBlockState(s.blockPosition()).getBlock() instanceof SuitStand)));
      free.sort(Comparator.comparingDouble(p::distanceToSqr));
      SuitData d = PowerSystem.data(p);
      int sent = 0;
      for (BlockPos pos : stands) {
         if (!(level.getBlockState(pos).getBlock() instanceof SuitStand) || SuitStand.on(level, pos) != null || expected(level, pos)) {
            continue;
         }
         ParkedSuit s = null;
         if (!free.isEmpty()) {
            s = free.remove(0);
         } else if (!d.hangar.isEmpty()) {
            StoredSuit kept = d.hangar.get(0);
            ParkedSuit made = ParkedSuit.make(p, entry(p, sent), p.getYRot());
            kept.pieces.forEach((slot, stack) -> made.setItemSlot(slot, stack));
            made.busy = true;
            if (made.suit() != null && level.addFreshEntity(made)) {
               d.hangar.remove(kept);
               s = made;
            }
         }
         if (s == null) {
            break;
         }
         s.home = SuitStand.home(level, pos);
         home(s, sent++ * 8);
      }
      return sent;
   }

   // ---- every tick ----

   private static void tick(MinecraftServer server) {
      for (Iterator<Map.Entry<UUID, Squad>> i = SQUADS.entrySet().iterator(); i.hasNext(); ) {
         var one = i.next();
         ServerPlayer p = server.getPlayerList().getPlayer(one.getKey());
         Squad sq = one.getValue();
         sq.units.removeIf(u -> u.s.isRemoved());
         boolean gone = p == null || !p.isAlive() || p.isSpectator() || sq.units.stream().anyMatch(u -> u.s.level() != p.level());
         if (gone || !able(p) || sq.units.isEmpty() && sq.away.isEmpty()) {
            i.remove();
            disband(sq);
            if (!gone) {
               PowerSystem.message(p, sq.units.isEmpty() ? "No suits are left in the party" : "The Legion Core is out. The suits fly home");
            }
            continue;
         }
         squad(p, sq);
         if (sq.quiet > 900) {
            i.remove();
            disband(sq);
            PowerSystem.message(p, "All quiet. The suits fly home");
         }
      }
      for (Trip t : List.copyOf(TRIPS)) {
         if (t.s.isRemoved() || t.s.home == null || step(server, t)) {
            TRIPS.remove(t);
         }
      }
   }

   private static void squad(ServerPlayer p, Squad sq) {
      sq.age++;
      sq.quiet++;
      for (Calls.Spot spot : List.copyOf(sq.away.keySet())) {
         ServerLevel there = p.server.getLevel(ResourceKey.create(Registries.DIMENSION, spot.level()));
         if (there != null && there.getEntity(spot.suit()) instanceof ParkedSuit s) {
            sq.away.remove(spot);
            if (!s.busy && s.suit() != null) {
               enlist(p, sq, s);
            }
         } else if (sq.away.merge(spot, 1, Integer::sum) > 140) {
            sq.away.remove(spot);
         }
      }
      if (sq.target != null && !fair(p, sq.target)) {
         sq.target = null;
         PowerSystem.message(p, "Target down");
      }
      if (sq.age % 8 == 0) {
         List<LivingEntity> foes = !sq.all ? List.of() : p.serverLevel().getEntitiesOfClass(LivingEntity.class, p.getBoundingBox().inflate(REACH),
            e -> fair(p, e) && (e instanceof Enemy || e instanceof Mob m && m.getTarget() == p)).stream().sorted(Comparator.comparingDouble(p::distanceToSqr)).limit(16).toList();
         for (Unit u : sq.units) {
            u.foe = sq.target != null ? sq.target : foes.isEmpty() ? null : foes.contains(u.foe) ? u.foe : foes.get(u.n % foes.size());
         }
         if (!foes.isEmpty() || sq.target != null) {
            sq.quiet = 0;
         } else if (sq.all && sq.quiet > 60) {
            sq.all = false;
            PowerSystem.message(p, "All clear");
         }
      }
      for (Unit u : sq.units) {
         fly(p, sq, u);
      }
   }

   private static void fly(ServerPlayer p, Squad sq, Unit u) {
      ParkedSuit s = u.s;
      ServerLevel level = p.serverLevel();
      LivingEntity foe = u.foe != null && fair(p, u.foe) && u.foe.distanceToSqr(p) < 80 * 80 ? u.foe : null;
      int side = u.n % 2 == 0 ? 1 : -1, n = sq.units.size();
      Vec3 want;
      boolean dive = false;
      if (foe != null) {
         Vec3 mid = foe.getBoundingBox().getCenter();
         double wide = foe.getBbWidth() * 0.6;
         if (--u.dive < 0) {
            dive = true;
            want = mid;
            if (s.getBoundingBox().inflate(0.5).intersects(foe.getBoundingBox())) {
               u.dive = 90 + level.random.nextInt(70);
               hit(p, s, foe, 9);
               foe.knockback(0.7, s.getX() - foe.getX(), s.getZ() - foe.getZ());
               level.sendParticles(ParticleTypes.CRIT, mid.x, mid.y, mid.z, 14, 0.3, 0.4, 0.3, 0.35);
               level.playSound(null, s, ModContent.SERVO.get(), SoundSource.PLAYERS, 0.9F, 0.7F);
               u.speed = new Vec3(u.speed.x * 0.7, 0.65, u.speed.z * 0.7);
            } else if (u.dive < -40) {
               u.dive = 80;
            }
         } else {
            double a = u.n * Mth.TWO_PI / Math.max(1, n) + sq.age * 0.035 * side, r = wide + 6 + u.n % 3 * 1.7;
            want = mid.add(Math.cos(a) * r, 1.6 + u.n % 3 * 1.5 + Math.sin(sq.age * 0.07 + u.n) * 0.4, Math.sin(a) * r);
         }
      } else {
         // a crescent behind and above their shoulders, two deep
         float a = n < 2 ? 150 : 105 + 150F * u.n / (n - 1);
         double r = 3.6 + n * 0.12 + u.n % 2 * 1.5;
         want = p.position().add(Vec3.directionFromRotation(0, p.yBodyRot + a).scale(r)).add(0, 1.4 + u.n % 2 * 1.3 + Math.sin(sq.age * 0.06 + u.n * 1.3) * 0.18, 0);
      }
      for (int i = 0; i < 6 && !dive && level.getBlockState(BlockPos.containing(want.x, want.y + 0.9, want.z)).isSuffocating(level, BlockPos.containing(want)); i++) {
         want = want.add(0, 1, 0);
      }
      Vec3 gap = want.subtract(s.position().add(0, dive ? 0.9 : 0, 0));
      double far = gap.length(), top = dive ? 1.25 : far > 18 ? 1.7 : 0.95;
      Vec3 go = far < 1.0E-3 ? Vec3.ZERO : gap.scale(Math.min(top, far * (dive ? 0.6 : 0.16)) / far);
      u.speed = u.speed.lerp(go, dive ? 0.34 : 0.2);
      s.setPos(s.position().add(u.speed));
      s.setDeltaMovement(Vec3.ZERO);
      s.fallDistance = 0;
      double flat = u.speed.horizontalDistance();
      float yaw = foe != null && flat < 0.8 ? to(s, foe.position()) : flat > 0.28 ? (float)(Mth.atan2(u.speed.z, u.speed.x) * Mth.RAD_TO_DEG) - 90 : p.yHeadRot;
      s.face(Mth.rotLerp(0.3F, s.getYRot(), yaw));
      boolean clear = foe != null && level.clip(new ClipContext(s.getEyePosition(), foe.getBoundingBox().getCenter(), ClipContext.Block.COLLIDER, ClipContext.Fluid.NONE, s)).getType() == HitResult.Type.MISS;
      if (u.reload > 0) {
         u.reload--;
      }
      if (foe != null && !dive && clear && u.reload == 0 && s.distanceToSqr(foe) < 22 * 22) {
         u.reload = 16 + level.random.nextInt(12);
         u.aim = 13;
      }
      if (u.aim > 0) {
         u.aim--;
         if (foe == null) {
            u.aim = 0;
         } else {
            Vec3 line = foe.getBoundingBox().getCenter().subtract(s.getEyePosition());
            s.setXRot((float)-(Mth.atan2(line.y, line.horizontalDistance()) * Mth.RAD_TO_DEG));
            s.face(Mth.rotLerp(0.7F, s.getYRot(), to(s, foe.position())));
            if (u.aim == 8) {
               shoot(p, s, foe);
            }
         }
      } else {
         s.setXRot(s.getXRot() * 0.8F);
      }
      s.state((dive || flat > 0.5 && u.aim == 0 ? ParkedSuit.FLYING : ParkedSuit.HOVER) | (u.aim > 0 ? ParkedSuit.AIM : 0));
      if ((sq.age + u.n * 7) % 46 == 0) {
         level.playSound(null, s, ModContent.THRUSTER_START.get(), SoundSource.PLAYERS, 0.18F, 1.3F);
      }
   }

   static float to(Entity from, Vec3 at) {
      return (float)(Mth.atan2(at.z - from.getZ(), at.x - from.getX()) * Mth.RAD_TO_DEG) - 90;
   }

   static void shoot(ServerPlayer p, ParkedSuit s, LivingEntity foe) {
      Vec3 at = foe.getBoundingBox().getCenter(), on = at.subtract(s.getEyePosition()).normalize();
      Vec3 from = s.getEyePosition().add(Vec3.directionFromRotation(0, s.getYRot() + 90).scale(0.34)).add(0, -0.28, 0).add(on.scale(0.8));
      Blueprint b = Forge.of(s.suit());
      PacketDistributor.sendToPlayersTrackingEntity(s, new BeamPayload(from, at, b == null ? 0x7FE8FF : b.glow, 0.1F, true));
      s.level().playSound(null, s, ModContent.PULSE_FIRE.get(), SoundSource.PLAYERS, 0.5F, 0.95F + s.getRandom().nextFloat() * 0.25F);
      hit(p, s, foe, 6);
   }

   /** Counts as the owner's own work, so the drops and the experience are theirs. */
   private static void hit(ServerPlayer p, ParkedSuit s, LivingEntity foe, float much) {
      foe.invulnerableTime = 0;                                  // a dozen suits fire at once, and each of them should count
      foe.hurt(new DamageSource(p.registryAccess().registryOrThrow(Registries.DAMAGE_TYPE).getHolderOrThrow(DamageTypes.PLAYER_ATTACK), s, p), much);
   }

   /** One tick of the way home; true when it is over. */
   private static boolean step(MinecraftServer server, Trip t) {
      ParkedSuit s = t.s;
      if (t.wait-- > 0) {
         s.setDeltaMovement(Vec3.ZERO);
         return false;
      }
      Home h = s.home;
      ServerLevel to = server.getLevel(ResourceKey.create(Registries.DIMENSION, h.level));
      if (t.from == null) {
         t.from = s.position();
         t.far = h.hangar || to != s.level() || s.distanceToSqr(h.at.x, h.at.y, h.at.z) > 64 * 64;
         t.length = t.far ? 34 : Mth.clamp((int)(t.from.distanceTo(h.at) * 1.1) + 14, 18, 70);
         lift(s);
         s.level().playSound(null, s, ModContent.THRUSTER_START.get(), SoundSource.PLAYERS, 0.6F, 0.9F);
         if (t.far && to != null && !h.hangar) {
            BlockPos at = BlockPos.containing(h.at);
            to.getChunkSource().addRegionTicket(TicketType.PORTAL, new ChunkPos(at), 3, at);
         }
      }
      t.t++;
      if (t.far) {
         if (t.t <= t.length) {                                  // up and away over the horizon
            Vec3 way = h.hangar || to != s.level() ? Vec3.directionFromRotation(0, s.getYRot()) : new Vec3(h.at.x - t.from.x, 0, h.at.z - t.from.z).normalize();
            double k = Math.min(1, t.t / 20.0) * 1.1;
            s.setPos(s.position().add(way.x * k, 0.25 + k * 0.5, way.z * k));
            s.face(Mth.rotLerp(0.3F, s.getYRot(), (float)(Mth.atan2(way.z, way.x) * Mth.RAD_TO_DEG) - 90));
            return false;
         }
         if (h.hangar) {
            ServerPlayer p = s.owner() == null ? null : server.getPlayerList().getPlayer(s.owner());
            if (p != null && PowerSystem.data(p).hangar.size() < 16) {
               StoredSuit kept = new StoredSuit(s.suit());
               for (EquipmentSlot slot : SuitHelper.ARMOR) {
                  if (!s.getItemBySlot(slot).isEmpty()) {
                     kept.pieces.put(slot, s.getItemBySlot(slot).copy());
                     s.setItemSlot(slot, ItemStack.EMPTY);
                  }
               }
               PowerSystem.data(p).hangar.add(kept);
               s.home = null;
               s.discard();
               return true;
            }
            if (p != null) {                                     // no room: it comes back and stands beside them
               s.setPos(p.getX() + 1.5, p.getY(), p.getZ());
            }
         } else if (to != null) {
            if (!to.areEntitiesLoaded(ChunkPos.asLong(BlockPos.containing(h.at))) && t.t < t.length + 260) {
               return false;
            }
            ParkedSuit there = move(s, to, h.at, h.yaw);
            if (there != null) {
               settle(there);
               return true;
            }
         }
         s.home = null;
         s.rest();
         Calls.remember(s);
         return true;
      }
      float k = Math.min(1, t.t / (float)t.length), e = k * k * (3 - 2 * k);
      Vec3 was = s.position(), at = t.from.lerp(h.at, e).add(0, Math.sin(Math.PI * e) * Math.min(6, t.from.distanceTo(h.at) * 0.25 + 1.2), 0);
      s.setPos(at);
      s.setDeltaMovement(Vec3.ZERO);
      boolean last = t.length - t.t < 12;
      double dx = at.x - was.x, dz = at.z - was.z;
      s.face(Mth.rotLerp(last ? 0.35F : 0.3F, s.getYRot(), last || dx * dx + dz * dz < 1.0E-3 ? h.yaw : (float)(Mth.atan2(dz, dx) * Mth.RAD_TO_DEG) - 90));
      s.state(last || dx * dx + dz * dz < 0.12 ? ParkedSuit.HOVER : ParkedSuit.FLYING);
      if (k >= 1) {
         s.setPos(h.at);
         settle(s);
         return true;
      }
      return false;
   }

   private static void settle(ParkedSuit s) {
      s.face(s.home.yaw);
      s.setXRot(0);
      s.home = null;
      s.rest();
      Calls.remember(s);
      s.level().playSound(null, s, ModContent.SERVO.get(), SoundSource.PLAYERS, 0.7F, 0.9F);
   }
}
