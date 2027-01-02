package dev.skyforge.ai.heart;

import dev.skyforge.registry.ModContent;
import dev.skyforge.ai.gear.Gear;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;
import net.minecraft.resources.ResourceKey;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.level.TicketType;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.phys.Vec3;
import net.neoforged.bus.api.EventPriority;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.entity.living.LivingDeathEvent;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;
import net.neoforged.neoforge.network.PacketDistributor;

/**
 * Flying an empty suit from where you sit. The pilot's own self goes into the suit, so everything a suit can do works as it
 * always does, and a stand-in keeps their place at home. Where home is, and how they were, is written into the player's own
 * file first: whatever happens out there, or to the game, they wake up where they sat down.
 */
public final class Remote {
   private static final String KEY = "skyforge_remote";
   public static final String MODULE = "remote_module";
   private static final Map<UUID, StandIn> LIVE = new HashMap<>();

   private Remote() {
   }

   static void listen() {
      NeoForge.EVENT_BUS.addListener((PlayerTickEvent.Post e) -> {
         if (e.getEntity() instanceof ServerPlayer p && on(p)) {
            tick(p);
         }
      });
      // what would kill the pilot only breaks the link
      NeoForge.EVENT_BUS.addListener(EventPriority.HIGHEST, (LivingDeathEvent e) -> {
         if (e.getEntity() instanceof ServerPlayer p && on(p)) {
            e.setCanceled(true);
            p.setHealth(1);
            end(p, "Suit knocked out. Link lost");
         }
      });
      NeoForge.EVENT_BUS.addListener((PlayerEvent.PlayerLoggedOutEvent e) -> {
         StandIn s = LIVE.remove(e.getEntity().getUUID());
         if (s != null) {
            s.discard();
         }
      });
   }

   public static boolean on(ServerPlayer p) {
      return p.getPersistentData().contains(KEY);
   }

   /** Can this suit be flown from afar? Says why not, or null when it can. */
   static String refuses(ParkedSuit s) {
      Suit suit = s.suit();
      if (suit == null || suit.nano()) {
         return "Only a normal suit can be flown from afar";
      }
      if (SuitHelper.worn(s, EquipmentSlot.CHEST) == null || Gear.in(s.getItemBySlot(EquipmentSlot.CHEST)).stream().noneMatch(m -> m.id().equals(MODULE))) {
         return suit.displayName + " needs a Remote Module first. Wear it and use the module";
      }
      return SuitHelper.powered(s) ? null : suit.displayName + " has no working core";
   }

   /** The suit is found: go. */
   static void link(ServerPlayer p, ParkedSuit s) {
      String no = refuses(s);
      if (no != null) {
         PowerSystem.message(p, no);
         s.rest();
         return;
      }
      CompoundTag k = new CompoundTag();
      k.putString("level", p.level().dimension().location().toString());
      k.putDouble("x", p.getX());
      k.putDouble("y", p.getY());
      k.putDouble("z", p.getZ());
      k.putFloat("yaw", p.getYRot());
      k.putFloat("health", p.getHealth());
      k.putInt("food", p.getFoodData().getFoodLevel());
      k.putFloat("full", p.getFoodData().getSaturationLevel());
      ListTag worn = new ListTag();
      StandIn body = StandIn.of(p);
      for (EquipmentSlot slot : SuitHelper.ARMOR) {
         ItemStack piece = p.getItemBySlot(slot);
         worn.add(piece.isEmpty() ? new CompoundTag() : piece.save(p.registryAccess()));
         body.setItemSlot(slot, piece.copy());
      }
      k.put("worn", worn);
      p.getPersistentData().put(KEY, k);
      for (EquipmentSlot slot : SuitHelper.ARMOR) {
         p.setItemSlot(slot, ItemStack.EMPTY);
      }
      p.serverLevel().addFreshEntity(body);
      LIVE.put(p.getUUID(), body);
      hold(p, k);
      ServerLevel there = (ServerLevel)s.level();
      p.teleportTo(there, s.getX(), s.getY(), s.getZ(), s.getYRot(), 0);
      p.setDeltaMovement(Vec3.ZERO);
      p.fallDistance = 0;
      for (EquipmentSlot slot : SuitHelper.ARMOR) {
         p.setItemSlot(slot, s.getItemBySlot(slot).copy());
         s.setItemSlot(slot, ItemStack.EMPTY);
      }
      Calls.forget(s);
      s.discard();
      p.setHealth(p.getMaxHealth());
      p.getFoodData().setFoodLevel(20);
      tell(p, true);
      PowerSystem.sound(p, ModContent.SERVO.get(), 0.9F, 1.3F);
      PowerSystem.message(p, "Remote link open. Hold R to come back");
   }

   private static void tell(ServerPlayer p, boolean on) {
      CompoundTag k = p.getPersistentData().getCompound(KEY);
      boolean same = k.getString("level").equals(p.level().dimension().location().toString());
      PacketDistributor.sendToPlayer(p, new RemoteLink(on, same, k.getDouble("x"), k.getDouble("y"), k.getDouble("z")));
   }

   /** Keeps the place they sit in awake, so the stand-in stays. */
   private static void hold(ServerPlayer p, CompoundTag k) {
      ServerLevel home = home(p, k);
      BlockPos at = BlockPos.containing(k.getDouble("x"), k.getDouble("y"), k.getDouble("z"));
      home.getChunkSource().addRegionTicket(TicketType.PORTAL, new ChunkPos(at), 3, at);
   }

   private static ServerLevel home(ServerPlayer p, CompoundTag k) {
      ResourceLocation id = ResourceLocation.tryParse(k.getString("level"));
      ServerLevel level = id == null ? null : p.server.getLevel(ResourceKey.create(Registries.DIMENSION, id));
      return level == null ? p.server.overworld() : level;
   }

   private static void tick(ServerPlayer p) {
      StandIn body = LIVE.get(p.getUUID());
      if (body == null) {                                // they left, or the game did, in the middle of it
         if (p.tickCount > 5) {
            end(p, "You're back in your own body");
         }
         return;
      }
      if (SuitHelper.active(p) == null) {
         end(p, "No suit left to fly. Link closed");
         return;
      }
      if (!SuitHelper.powered(p)) {
         end(p, "The suit's core is gone. Link lost");
         return;
      }
      if (p.tickCount % 60 == 0) {
         hold(p, p.getPersistentData().getCompound(KEY));
         p.getFoodData().setFoodLevel(20);
         tell(p, true);
      }
   }

   /** The suit stays where it is, standing; the pilot is home again just as they were. */
   static void end(ServerPlayer p, String why) {
      CompoundTag k = p.getPersistentData().getCompound(KEY);
      p.getPersistentData().remove(KEY);                 // first, so nothing here can run twice
      StandIn body = LIVE.remove(p.getUUID());
      Calls.drop(p);
      PowerSystem.setFlying(p, false);
      ParkedSuit s = ParkedSuit.make(p, p.position(), p.yBodyRot);
      s.busy = true;
      for (EquipmentSlot slot : SuitHelper.ARMOR) {
         ItemStack piece = p.getItemBySlot(slot);
         if (SuitHelper.worn(p, slot) != null) {
            s.setItemSlot(slot, piece);
         } else if (!piece.isEmpty() && !p.getInventory().add(piece)) {
            p.drop(piece, false);
         }
         p.setItemSlot(slot, ItemStack.EMPTY);
      }
      if (s.suit() != null) {
         if (p.level().addFreshEntity(s)) {
            s.rest();
            Calls.remember(s);
         } else {
            for (EquipmentSlot slot : SuitHelper.ARMOR) {
               if (!s.getItemBySlot(slot).isEmpty() && !p.getInventory().add(s.getItemBySlot(slot))) {
                  p.drop(s.getItemBySlot(slot), false);
               }
            }
         }
      }
      p.stopRiding();
      p.teleportTo(home(p, k), k.getDouble("x"), k.getDouble("y"), k.getDouble("z"), k.getFloat("yaw"), 0);
      p.setDeltaMovement(Vec3.ZERO);
      p.fallDistance = 0;
      p.clearFire();
      p.setTicksFrozen(0);
      p.setAirSupply(p.getMaxAirSupply());
      ListTag worn = k.getList("worn", Tag.TAG_COMPOUND);
      for (int i = 0; i < SuitHelper.ARMOR.length && i < worn.size(); i++) {
         p.setItemSlot(SuitHelper.ARMOR[i], ItemStack.parseOptional(p.registryAccess(), worn.getCompound(i)));
      }
      p.setHealth(Math.max(1, k.getFloat("health")));
      p.getFoodData().setFoodLevel(k.getInt("food"));
      p.getFoodData().setSaturation(k.getFloat("full"));
      if (body != null) {
         body.discard();
      }
      PacketDistributor.sendToPlayer(p, new RemoteLink(false, true, 0, 0, 0));
      PowerSystem.sound(p, ModContent.SERVO.get(), 0.7F, 0.9F);
      PowerSystem.message(p, why);
   }
}
