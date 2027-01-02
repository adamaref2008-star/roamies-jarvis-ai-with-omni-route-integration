package dev.skyforge.ai.heart;

import dev.skyforge.deploy.NovaSeedItem;
import dev.skyforge.deploy.StoredSuit;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.power.SuitData;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitArmorItem;
import dev.skyforge.suit.SuitHelper;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.core.HolderLookup;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;
import net.minecraft.resources.ResourceKey;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.level.TicketType;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.enchantment.EnchantmentEffectComponents;
import net.minecraft.world.item.enchantment.EnchantmentHelper;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.saveddata.SavedData;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.server.ServerStoppedEvent;
import net.neoforged.neoforge.event.tick.ServerTickEvent;

/** Stepping out of a suit, walking back in, and calling it from wherever it was left. */
public final class Calls {
   private enum Stage { OUT, FETCH, FLY, WALK, CLOSE, LAND }

   private static final class Job {
      Stage stage;
      ParkedSuit suit;
      int t, length;
      Vec3 from, push;
      Spot spot;
      boolean hurry, remote;
   }

   /** Where a suit was last seen. */
   record Spot(UUID suit, UUID owner, ResourceLocation level, BlockPos at, String name, int tier, String core) {
   }

   private static final Map<UUID, Job> JOBS = new HashMap<>();

   private Calls() {
   }

   static void listen() {
      NeoForge.EVENT_BUS.addListener((ServerTickEvent.Post e) -> tick(e.getServer()));
      NeoForge.EVENT_BUS.addListener((ServerStoppedEvent e) -> JOBS.clear());
   }

   static boolean busy(ServerPlayer p) {
      return JOBS.containsKey(p.getUUID()) || PowerSystem.data(p).deploying != null;
   }

   /** Ends whatever a suit was doing for them. */
   static void drop(ServerPlayer p) {
      Job j = JOBS.remove(p.getUUID());
      if (j != null && j.suit != null && !j.suit.isRemoved()) {
         j.suit.rest();
      }
   }

   private static void say(ServerPlayer p, String what) {
      PowerSystem.message(p, what);
   }

   private static Job start(ServerPlayer p, Stage stage, ParkedSuit suit) {
      Job j = new Job();
      j.stage = stage;
      j.suit = suit;
      if (suit != null) {
         suit.busy = true;
         j.from = suit.position();
      }
      JOBS.put(p.getUUID(), j);
      return j;
   }

   /** R held down: a nano suit folds into its core; any other suit opens, lets you out and stays standing there. */
   static void takeOff(ServerPlayer p) {
      takeOff(p, null);
   }

   /** With a home given the suit flies there by itself once you are out; a nano suit then stays a suit as well. */
   static void takeOff(ServerPlayer p, Party.Home home) {
      if (Remote.on(p)) {
         Remote.end(p, "Back home. The suit waits where you left it");
         return;
      }
      Suit suit = SuitHelper.active(p);
      if (suit == null || p.isSpectator() || p.getVehicle() != null || JOBS.containsKey(p.getUUID()) || PowerSystem.data(p).deploying != null) {
         return;
      }
      if (Jets.only(p)) {
         Jets.off(p);
         return;
      }
      boolean held = p.getAbilities().flying || p.isInWater() || p.onClimbable();      // nothing to fall from
      if (!held && (PowerSystem.data(p).flying || !p.onGround())) {
         Vec3 from = p.position();
         if (p.level().clip(new ClipContext(from, from.add(0, -24, 0), ClipContext.Block.COLLIDER, ClipContext.Fluid.ANY, p)).getType() == HitResult.Type.MISS) {
            say(p, "Too high up. Fly lower, then hold R");
            return;
         }
         PowerSystem.setFlying(p, false);
         start(p, Stage.LAND, null);
         say(p, "Landing, then opening up");
         return;
      }
      PowerSystem.setFlying(p, false);
      if (suit.nano() && home == null) {
         if (NovaSeedItem.toggle(p)) {
            return;
         }                                               // nothing to fold it into: it is left standing like the others
      }
      for (EquipmentSlot slot : SuitHelper.ARMOR) {
         if (SuitHelper.worn(p, slot) != null && EnchantmentHelper.has(p.getItemBySlot(slot), EnchantmentEffectComponents.PREVENT_ARMOR_CHANGE)) {
            say(p, "Something you're wearing won't come off");
            return;
         }
      }
      ParkedSuit s = ParkedSuit.make(p, p.position(), p.yBodyRot);
      s.busy = true;
      for (EquipmentSlot slot : SuitHelper.ARMOR) {
         if (SuitHelper.worn(p, slot) != null) {
            s.setItemSlot(slot, p.getItemBySlot(slot));
            p.setItemSlot(slot, ItemStack.EMPTY);
         }
      }
      if (!p.level().addFreshEntity(s)) {                // refused: give everything straight back
         for (EquipmentSlot slot : SuitHelper.ARMOR) {
            if (!s.getItemBySlot(slot).isEmpty()) {
               p.setItemSlot(slot, s.getItemBySlot(slot));
            }
         }
         return;
      }
      s.home = home;
      remember(s);
      s.state(ParkedSuit.OPEN);
      Job j = start(p, Stage.OUT, s);
      for (int turn : new int[]{0, 45, -45, 90, -90, 135, -135, 180}) {
         Vec3 way = Vec3.directionFromRotation(0, p.yBodyRot + turn);
         if (p.level().noCollision(p, p.getBoundingBox().move(way.scale(1.2)))) {
            j.push = way;
            break;
         }
      }
      PowerSystem.sound(p, ModContent.SERVO.get(), 0.9F, 0.8F);
      say(p, suit.displayName + " is standing by");
   }

   /** X with no suit on. */
   static void call(ServerPlayer p) {
      if (SuitHelper.active(p) != null && !Jets.only(p) || p.isSpectator() || JOBS.containsKey(p.getUUID()) || PowerSystem.data(p).deploying != null) {
         return;
      }
      ItemStack heart = Heart.get(p);
      if (heart.isEmpty()) {
         say(p, "Put a core in your heart slot first (hold one and right-click)");
         return;
      }
      if (heart.getItem() instanceof NovaSeedItem && !NovaSeedItem.contents(heart).isEmpty()) {
         Heart.nano(p);
         return;
      }
      summon(p, false);
   }

   /** In an emergency nobody asks for a core first, and the suit flies flat out. False when there is none to come. */
   static boolean hurry(ServerPlayer p) {
      return !busy(p) && summon(p, true);
   }

   private static boolean summon(ServerPlayer p, boolean hurry) {
      ParkedSuit near = null;
      for (ParkedSuit s : p.serverLevel().getEntities(dev.skyforge.ai.gear.Gear.PARKED.get(), s -> p.getUUID().equals(s.owner()) && s.ghost == 0 && (!s.busy || Party.flying(s)) && s.suit() != null)) {
         near = near == null || s.distanceToSqr(p) < near.distanceToSqr(p) ? s : near;
      }
      if (near != null) {
         fly(p, near, hurry);
         return true;
      }
      Spot last = Spots.of(p.server).last(p.getUUID());
      ServerLevel there = last == null ? null : p.server.getLevel(ResourceKey.create(Registries.DIMENSION, last.level));
      if (there != null) {
         there.getChunkSource().addRegionTicket(TicketType.PORTAL, new ChunkPos(last.at), 3, last.at);
         Job j = start(p, Stage.FETCH, null);
         j.spot = last;
         j.hurry = hurry;
         if (!hurry) {
            say(p, "Calling your suit from far away");
         }
         return true;
      }
      return stored(p, hurry);
   }

   /** Why this can't be done right now, or null. */
   private static String hindered(ServerPlayer p) {
      return SuitHelper.active(p) != null ? Jets.only(p) ? "Take the jets off first." : "Get out of the suit first: hold R."
         : p.isSpectator() || p.isPassenger() || busy(p) || Remote.on(p) ? "Not right now."
         : !p.onGround() && !p.isInWater() ? "Stand somewhere safe first. Your body stays there." : null;
   }

   /** Take the controls of a suit that is awake. */
   static String remote(ServerPlayer p, ParkedSuit s) {
      String no = hindered(p);
      no = no == null ? Hearts.refuses(p, s) : no;
      if (no != null) {
         return no;
      }
      if (s.busy && !Party.flying(s)) {
         return "That suit is busy.";
      }
      Party.release(s);
      Remote.link(p, s);
      return "";
   }

   /** Or of one in a place that has to be woken first. */
   static String remote(ServerPlayer p, Spot spot) {
      String no = hindered(p);
      ServerLevel there = p.server.getLevel(ResourceKey.create(Registries.DIMENSION, spot.level));
      if (no != null || there == null) {
         return no != null ? no : "That suit can't be reached.";
      }
      there.getChunkSource().addRegionTicket(TicketType.PORTAL, new ChunkPos(spot.at), 3, spot.at);
      Job j = start(p, Stage.FETCH, null);
      j.spot = spot;
      j.remote = true;
      return "Opening the link to your suit";
   }

   /** Nothing is standing anywhere: the last one put away in the hangar comes. */
   private static boolean stored(ServerPlayer p, boolean hurry) {
      SuitData d = PowerSystem.data(p);
      if (d.hangar.isEmpty()) {
         if (!hurry) {
            say(p, "No suit to call. Hold R to step out of one and it waits for you");
         }
         return false;
      }
      StoredSuit kept = d.hangar.get(d.hangar.size() - 1);
      ParkedSuit s = ParkedSuit.make(p, away(p, hurry), p.getYRot() + 180);
      kept.pieces.forEach((slot, stack) -> s.setItemSlot(slot, stack));
      if (p.level().addFreshEntity(s)) {
         d.hangar.remove(kept);
         fly(p, s, hurry);
         return true;
      }
      return false;
   }

   private static Vec3 away(ServerPlayer p, boolean hurry) {
      return p.position().add(Vec3.directionFromRotation(0, p.getYRot()).scale(hurry ? 18 : 34)).add(0, hurry ? 8 : 20, 0);
   }

   private static void fly(ServerPlayer p, ParkedSuit s, boolean hurry) {
      Party.release(s);
      if (s.level() != p.level() || s.distanceToSqr(p) > 56 * 56) {   // too far to watch: it comes in over the horizon
         ParkedSuit here = ParkedSuit.make(p, away(p, hurry), p.getYRot() + 180);
         for (EquipmentSlot slot : SuitHelper.ARMOR) {
            here.setItemSlot(slot, s.getItemBySlot(slot).copy());
         }
         here.busy = true;
         if (!p.level().addFreshEntity(here)) {
            s.rest();
            return;
         }
         for (EquipmentSlot slot : SuitHelper.ARMOR) {
            s.setItemSlot(slot, ItemStack.EMPTY);
         }
         forget(s);
         s.discard();
         s = here;
      }
      Job j = start(p, Stage.FLY, s);
      j.length = Mth.clamp((int)(Math.sqrt(s.distanceToSqr(p)) * (hurry ? 0.3 : 0.9)) + (hurry ? 6 : 12), hurry ? 8 : 20, hurry ? 16 : 46);
      j.hurry = hurry;
      s.setNoGravity(true);
      s.noPhysics = true;
      s.state(ParkedSuit.FLYING);
      PowerSystem.sound(p, ModContent.THRUSTER_START.get(), 0.8F, 0.9F);
      if (!hurry) {
         say(p, s.getName().getString() + " is on its way");
      }
   }

   /** Right-clicked: it opens and you step in. */
   static void board(ServerPlayer p, ParkedSuit s) {
      if (SuitHelper.active(p) != null) {
         say(p, "You're already in a suit. Hold R to get out");
      } else if (!JOBS.containsKey(p.getUUID()) && PowerSystem.data(p).deploying == null) {
         start(p, Stage.WALK, s);
         s.state(ParkedSuit.OPEN);
         PowerSystem.sound(p, ModContent.SERVO.get(), 0.9F, 1);
      }
   }

   private static void tick(MinecraftServer server) {
      Iterator<Map.Entry<UUID, Job>> all = JOBS.entrySet().iterator();
      Map<UUID, ParkedSuit> found = new HashMap<>();
      Map<UUID, Job> asked = new HashMap<>();
      List<ServerPlayer> down = new ArrayList<>();
      while (all.hasNext()) {
         var one = all.next();
         Job j = one.getValue();
         ServerPlayer p = server.getPlayerList().getPlayer(one.getKey());
         boolean lost = p == null || !p.isAlive() || p.isSpectator() || j.suit != null && (j.suit.isRemoved() || j.suit.level() != p.level());
         if (lost) {
            if (j.suit != null && !j.suit.isRemoved()) {
               j.suit.rest();
            }
            all.remove();
            continue;
         }
         j.t++;
         if (j.stage == Stage.LAND) {
            p.fallDistance = 0;
            PowerSystem.data(p).lifesaverUsed = true;                // it is meant to come down
            boolean there = p.onGround() || p.isInWater();
            j.length = there ? j.length + 1 : 0;
            if (j.length >= 12) {
               all.remove();
               down.add(p);
            } else if (j.t > 90 || PowerSystem.data(p).flying || SuitHelper.active(p) == null) {        // took off again, or never arrived
               all.remove();
            }
         } else if (j.stage == Stage.FETCH) {
            ServerLevel there = server.getLevel(ResourceKey.create(Registries.DIMENSION, j.spot.level));
            if (there != null && there.getEntity(j.spot.suit) instanceof ParkedSuit s) {
               all.remove();
               found.put(p.getUUID(), s);
               asked.put(p.getUUID(), j);
            } else if (j.t > 120) {
               all.remove();
               if (there != null && there.areEntitiesLoaded(ChunkPos.asLong(j.spot.at))) {       // the place is there, the suit isn't
                  Spots.of(server).drop(j.spot.suit);
                  if (j.remote) {
                     say(p, "That suit isn't standing there any more");
                  } else {
                     stored(p, j.hurry);
                  }
               } else {
                  say(p, "Your suit can't be reached right now. Try again");
               }
            }
         } else if (step(p, j)) {
            all.remove();
         }
      }
      down.forEach(Calls::takeOff);
      found.forEach((who, s) -> {
         ServerPlayer p = server.getPlayerList().getPlayer(who);
         if (asked.get(who).remote) {
            String no = Hearts.refuses(p, s);
            if (no != null) {
               say(p, no);
            } else {
               Party.release(s);
               Remote.link(p, s);
            }
         } else {
            fly(p, s, asked.get(who).hurry);
         }
      });
   }

   /** One tick of a move; true when it is finished. */
   private static boolean step(ServerPlayer p, Job j) {
      ParkedSuit s = j.suit;
      switch (j.stage) {
         case OUT -> {
            if (j.push != null && j.t >= 5 && j.t <= 9) {
               p.setDeltaMovement(j.push.x * 0.24, p.getDeltaMovement().y, j.push.z * 0.24);
               p.hurtMarked = true;
            }
            if (j.t == 14) {
               s.state(0);
               PowerSystem.sound(p, ModContent.SERVO.get(), 0.7F, 1.2F);
            }
            if (j.t >= 22) {
               s.rest();
               remember(s);
               return true;
            }
         }
         case FLY -> {
            float t = Math.min(1, j.t / (float)j.length), k = t * t * (3 - 2 * t);
            Vec3 to = p.position(), was = s.position();
            Vec3 at = j.from.lerp(to, k).add(0, Math.sin(Math.PI * k) * Math.min(5, j.from.distanceTo(to) * 0.3 + 1), 0);
            s.setPos(at);
            s.setDeltaMovement(Vec3.ZERO);
            double dx = at.x - was.x, dz = at.z - was.z;
            boolean last = j.length - j.t < 8;
            float yaw = last || dx * dx + dz * dz < 1.0E-4 ? p.yBodyRot : (float)(Mth.atan2(dz, dx) * Mth.RAD_TO_DEG) - 90;
            s.face(Mth.rotLerp(last ? 0.45F : 0.35F, s.getYRot(), yaw));
            if (j.length - j.t == (j.hurry ? 6 : 9)) {
               s.state(ParkedSuit.OPEN);
               PowerSystem.sound(p, ModContent.SERVO.get(), 0.9F, 1);
            }
            if (j.t >= j.length) {
               j.stage = Stage.CLOSE;
               j.t = 0;
               s.state(0);
            }
         }
         case WALK -> {
            Vec3 gap = s.position().subtract(p.position());
            if (j.t < 9) {
               Vec3 go = new Vec3(gap.x, 0, gap.z).scale(1.0 / Math.max(2, 9 - j.t));
               p.setDeltaMovement(go.x, p.getDeltaMovement().y, go.z);
               p.hurtMarked = true;
            } else {
               if (gap.lengthSqr() > 0.02) {
                  p.teleportTo(s.getX(), s.getY(), s.getZ());
               }
               p.setDeltaMovement(Vec3.ZERO);
               p.hurtMarked = true;
               s.setNoGravity(true);
               s.noPhysics = true;
               s.state(0);
               j.stage = Stage.CLOSE;
               j.t = 0;
            }
         }
         case CLOSE -> {
            s.setPos(p.position());
            s.face(Mth.rotLerp(0.5F, s.getYRot(), p.yBodyRot));
            if (j.t >= (j.hurry ? 3 : 9)) {
               wear(p, s);
               return true;
            }
         }
         default -> {
            return true;
         }
      }
      return false;
   }

   private static void wear(ServerPlayer p, ParkedSuit s) {
      String name = s.getName().getString();
      for (EquipmentSlot slot : SuitHelper.ARMOR) {
         ItemStack piece = s.getItemBySlot(slot).copy(), old = p.getItemBySlot(slot);
         if (!(piece.getItem() instanceof SuitArmorItem)) {
            continue;
         }
         if (EnchantmentHelper.has(old, EnchantmentEffectComponents.PREVENT_ARMOR_CHANGE)) {
            if (!p.getInventory().add(piece)) {
               p.drop(piece, false);
            }
         } else {
            p.setItemSlot(slot, piece);
            if (!old.isEmpty() && !p.getInventory().add(old)) {
               p.drop(old, false);
            }
         }
      }
      forget(s);
      s.busy = true;
      s.ghost = 3;
      SuitData d = PowerSystem.data(p);
      d.visorOpen = true;
      d.visorTimer = 16;
      PowerSystem.sound(p, ModContent.SERVO.get(), 1, 1.1F);
      say(p, name + " online");
      if (!p.onGround() && p.fallDistance > 2) {               // caught in mid-air
         p.fallDistance = 0;
         PowerSystem.setFlying(p, true);
      }
   }

   /** Every place where a suit of theirs was last seen standing. */
   static List<Spot> spots(ServerPlayer p) {
      return Spots.of(p.server).all.values().stream().filter(s -> s.owner.equals(p.getUUID())).toList();
   }

   static void remember(ParkedSuit s) {
      if (s.owner() != null && s.level() instanceof ServerLevel level) {
         Hearts.Lock lock = Hearts.Lock.of(s);
         Spots.of(level.getServer()).put(new Spot(s.getUUID(), s.owner(), level.dimension().location(), s.blockPosition(), s.suit() == null ? "" : s.suit().displayName, lock.tier(), lock.core()));
      }
   }

   static void forget(ParkedSuit s) {
      if (s.level() instanceof ServerLevel level) {
         Spots.of(level.getServer()).drop(s.getUUID());
      }
   }

   /** Saved with the world, so a suit can be called from a place that isn't loaded. */
   private static final class Spots extends SavedData {
      private final Map<UUID, Spot> all = new LinkedHashMap<>();

      static Spots of(MinecraftServer server) {
         return server.getLevel(Level.OVERWORLD).getDataStorage().computeIfAbsent(new Factory<>(Spots::new, Spots::load), "skyforge_parked");
      }

      Spot last(UUID owner) {
         Spot out = null;
         for (Spot s : all.values()) {
            out = s.owner.equals(owner) ? s : out;
         }
         return out;
      }

      void put(Spot s) {
         if (!s.equals(all.get(s.suit))) {
            all.put(s.suit, s);
            setDirty();
         }
      }

      void drop(UUID suit) {
         if (all.remove(suit) != null) {
            setDirty();
         }
      }

      static Spots load(CompoundTag tag, HolderLookup.Provider look) {
         Spots out = new Spots();
         for (Tag t : tag.getList("suits", Tag.TAG_COMPOUND)) {
            CompoundTag c = (CompoundTag)t;
            ResourceLocation level = ResourceLocation.tryParse(c.getString("level"));
            if (level != null) {
               out.all.put(c.getUUID("suit"), new Spot(c.getUUID("suit"), c.getUUID("owner"), level, BlockPos.of(c.getLong("at")), c.getString("name"), c.getInt("tier"), c.getString("core")));
            }
         }
         return out;
      }

      @Override
      public CompoundTag save(CompoundTag tag, HolderLookup.Provider look) {
         ListTag list = new ListTag();
         for (Spot s : all.values()) {
            CompoundTag c = new CompoundTag();
            c.putUUID("suit", s.suit);
            c.putUUID("owner", s.owner);
            c.putString("level", s.level.toString());
            c.putLong("at", s.at.asLong());
            c.putString("name", s.name);
            c.putInt("tier", s.tier);
            c.putString("core", s.core);
            list.add(c);
         }
         tag.put("suits", list);
         return tag;
      }
   }
}
